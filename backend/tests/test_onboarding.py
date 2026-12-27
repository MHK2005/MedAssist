"""Four-step doctor onboarding, PMDC verification, audit, profile, account security."""

from datetime import UTC, date, datetime, timedelta

import pytest

from tests.test_doctor_application import ALL, PASS_CHECK, PNG, auth, pass_pmdc, upload

API = "/api/v1"


@pytest.fixture
def admin(client, db_session):
    from app.core.security import hash_password
    from app.models.user import User, UserRole

    db_session.add(User(email="admin@example.com", password_hash=hash_password("adminpass1"),
                        role=UserRole.ADMIN, full_name="Admin"))
    db_session.commit()
    token = client.post(f"{API}/auth/login", json={
        "email": "admin@example.com", "password": "adminpass1"}).json()["access_token"]
    return {"token": token}


@pytest.fixture
def dev_mode(monkeypatch):
    """Emails are not sent in tests, so the link is returned as it is in development."""
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "ENVIRONMENT", "development")


@pytest.fixture
def doctor(client, dev_mode, doctor_payload):
    body = client.post(f"{API}/auth/register", json=doctor_payload).json()
    return {"id": body["user"]["id"], "token": body["access_token"], "body": body}


def go_live(client, admin, doctor):
    for kind in ALL:
        upload(client, doctor["token"], kind)
    client.post(f"{API}/admin/doctors/{doctor['id']}/start-review", headers=auth(admin["token"]))
    assert pass_pmdc(client, admin, doctor["id"]).status_code == 200
    r = client.post(f"{API}/admin/doctors/{doctor['id']}/approve", headers=auth(admin["token"]))
    assert r.status_code == 200, r.text


def detail(client, admin, doctor_id):
    return client.get(f"{API}/admin/doctors/{doctor_id}", headers=auth(admin["token"])).json()


class TestRegistrationRules:
    def register(self, client, payload):
        return client.post(f"{API}/auth/register", json=payload)

    def test_valid_registration_creates_an_unverified_application(self, client, doctor):
        profile = doctor["body"]["user"]["doctor_profile"]
        assert profile["application_status"] == "pending" and profile["is_verified"] is False
        assert profile["public_id"] == f"MA-{doctor['id']:06d}"
        assert client.get(f"{API}/doctors").json()["total"] == 0

    @pytest.mark.parametrize("field", [
        "consultation_type", "consultation_fee", "availability", "accept_terms",
        "accept_privacy", "declare_accurate", "authorize_verification",
    ])
    def test_new_mandatory_fields(self, client, doctor_payload, field):
        payload = {k: v for k, v in doctor_payload.items() if k != field}
        assert self.register(client, payload).status_code == 422

    @pytest.mark.parametrize("field", ["accept_terms", "accept_privacy", "declare_accurate",
                                       "authorize_verification"])
    def test_every_consent_must_be_true(self, client, doctor_payload, field):
        assert self.register(client, {**doctor_payload, field: False}).status_code == 422

    def test_invalid_email(self, client, doctor_payload):
        assert self.register(client, {**doctor_payload, "email": "nope"}).status_code == 422

    @pytest.mark.parametrize("phone", ["12345", "0412345678", "abc"])
    def test_invalid_phone(self, client, doctor_payload, phone):
        assert self.register(client, {**doctor_payload, "phone": phone}).status_code == 422

    @pytest.mark.parametrize("password", ["short1A", "alllowercase1", "ALLUPPERCASE1", "NoDigitsHere"])
    def test_weak_password(self, client, doctor_payload, password):
        assert self.register(client, {**doctor_payload, "password": password}).status_code == 422

    def test_duplicate_email_and_pmdc(self, client, doctor, doctor_payload):
        again = {**doctor_payload, "license_number": "NEW-1", "cnic": "42101-7654321-1"}
        assert self.register(client, again).status_code == 409
        other = {**doctor_payload, "email": "o@example.com", "cnic": "42101-7654321-1"}
        assert self.register(client, other).status_code == 409

    def test_specialist_needs_a_postgraduate_qualification(self, client, doctor_payload):
        payload = {k: v for k, v in doctor_payload.items() if k != "postgraduate_qualifications"}
        assert self.register(client, payload).status_code == 422

    def test_general_physician_needs_no_specialist_qualification(self, client, doctor_payload):
        payload = {k: v for k, v in doctor_payload.items() if k != "postgraduate_qualifications"}
        assert self.register(client, {**payload, "specialty": "general_medicine"}).status_code == 201

    def test_in_clinic_needs_clinic_details(self, client, doctor_payload):
        payload = {k: v for k, v in doctor_payload.items() if k not in ("hospital_name", "clinic_address")}
        assert self.register(client, payload).status_code == 422
        online = {**payload, "consultation_type": "online", "availability": [
            {"weekday": 1, "start_time": "09:00:00", "end_time": "11:00:00", "consult_type": "online"}]}
        assert self.register(client, online).status_code == 201

    def test_schedule_rules(self, client, doctor_payload):
        slot = {"weekday": 0, "slot_minutes": 30, "consult_type": "both"}
        overlap = [{**slot, "start_time": "09:00:00", "end_time": "12:00:00"},
                   {**slot, "start_time": "11:00:00", "end_time": "14:00:00"}]
        backwards = [{**slot, "start_time": "12:00:00", "end_time": "09:00:00"}]
        online_only = {"consultation_type": "online", "availability": [
            {**slot, "start_time": "09:00:00", "end_time": "10:00:00", "consult_type": "in_person"}]}
        for bad in ({"availability": overlap}, {"availability": backwards}, online_only):
            assert self.register(client, {**doctor_payload, **bad}).status_code == 422

    def test_break_between_two_windows_is_allowed(self, client, doctor_payload, db_session):
        slot = {"weekday": 0, "slot_minutes": 30, "consult_type": "both"}
        payload = {**doctor_payload, "availability": [
            {**slot, "start_time": "09:00:00", "end_time": "12:00:00"},
            {**slot, "start_time": "13:00:00", "end_time": "16:00:00"}]}
        r = self.register(client, payload)
        assert r.status_code == 201
        from app.models.appointment import DoctorAvailability
        assert db_session.query(DoctorAvailability).count() == 2

    def test_negative_fee_rejected(self, client, doctor_payload):
        assert self.register(client, {**doctor_payload, "consultation_fee": "-1"}).status_code == 422

    def test_schedule_is_stored_in_the_real_tables(self, client, doctor):
        rows = client.get(f"{API}/doctors/me/availability", headers=auth(doctor["token"])).json()
        assert len(rows) == 1 and rows[0]["weekday"] == 0

    def test_submit_notifies_doctor_and_admins_and_writes_audit(self, client, admin, doctor):
        mine = client.get(f"{API}/notifications", headers=auth(doctor["token"])).json()
        assert mine["unread"] == 1 and "submitted" in mine["items"][0]["title"].lower()
        theirs = client.get(f"{API}/notifications", headers=auth(admin["token"])).json()
        assert any("New doctor application" == n["title"] for n in theirs["items"])
        assert detail(client, admin, doctor["id"])["audit"][-1]["action"] == "submitted"


class TestPmdcVerification:
    def prepared(self, client, admin, doctor):
        for kind in ALL:
            upload(client, doctor["token"], kind)
        client.post(f"{API}/admin/doctors/{doctor['id']}/start-review", headers=auth(admin["token"]))

    def approve(self, client, admin, doctor):
        return client.post(f"{API}/admin/doctors/{doctor['id']}/approve", headers=auth(admin["token"]))

    def test_cannot_approve_without_a_check(self, client, admin, doctor):
        self.prepared(client, admin, doctor)
        r = self.approve(client, admin, doctor)
        assert r.status_code == 409 and "No PMDC check" in str(r.json())

    def test_valid_check_then_approval_goes_live(self, client, admin, doctor):
        self.prepared(client, admin, doctor)
        check = pass_pmdc(client, admin, doctor["id"]).json()["latest_check"]
        assert check["result"] == "passed" and check["name_match"] is True
        assert self.approve(client, admin, doctor).status_code == 200
        assert client.get(f"{API}/doctors").json()["total"] == 1

    @pytest.mark.parametrize("status", ["invalid", "suspended", "expired"])
    def test_bad_registration_fails_the_check(self, client, admin, doctor, status):
        self.prepared(client, admin, doctor)
        check = pass_pmdc(client, admin, doctor["id"], registration_status=status).json()["latest_check"]
        assert check["result"] == "failed"
        assert self.approve(client, admin, doctor).status_code == 409

    def test_name_mismatch_fails(self, client, admin, doctor):
        self.prepared(client, admin, doctor)
        check = pass_pmdc(client, admin, doctor["id"], official_name="Fatima Noor").json()["latest_check"]
        assert check["result"] == "failed" and check["name_match"] is False
        assert "mismatch" in check["problems"].lower()
        assert self.approve(client, admin, doctor).status_code == 409

    def test_title_and_middle_name_differences_still_match(self, client, admin, doctor):
        self.prepared(client, admin, doctor)
        check = pass_pmdc(client, admin, doctor["id"], official_name="SANA BIBI REHMAN").json()["latest_check"]
        assert check["name_match"] is True

    def test_unconfirmed_qualification_is_inconclusive_not_passed(self, client, admin, doctor):
        self.prepared(client, admin, doctor)
        check = pass_pmdc(client, admin, doctor["id"], qualifications_confirmed=False).json()["latest_check"]
        assert check["result"] == "inconclusive"
        assert self.approve(client, admin, doctor).status_code == 409

    def test_specialist_qualification_must_be_confirmed(self, client, admin, doctor):
        self.prepared(client, admin, doctor)
        check = pass_pmdc(client, admin, doctor["id"], specialty_confirmed=False).json()["latest_check"]
        assert check["result"] == "inconclusive"

    def test_no_evidence_is_inconclusive(self, client, admin, doctor):
        self.prepared(client, admin, doctor)
        check = pass_pmdc(client, admin, doctor["id"], evidence_reference=None).json()["latest_check"]
        assert check["result"] == "inconclusive"

    def test_uploaded_documents_alone_never_verify(self, client, admin, doctor):
        for kind in ALL:
            upload(client, doctor["token"], kind)
        r = client.patch(f"{API}/admin/doctors/{doctor['id']}/status", headers=auth(admin["token"]),
                         json={"status": "active"})
        assert r.status_code == 409

    def test_rejection_and_info_request_need_reasons_and_are_audited(self, client, admin, doctor):
        for action in ("reject", "request-info", "suspend"):
            r = client.post(f"{API}/admin/doctors/{doctor['id']}/{action}",
                            headers=auth(admin["token"]), json={"reason": "x"})
            assert r.status_code == 422
        r = client.post(f"{API}/admin/doctors/{doctor['id']}/request-info",
                        headers=auth(admin["token"]), json={"reason": "CNIC photo is blurry"})
        assert r.status_code == 200 and r.json()["status"] == "info_required"
        status = client.get(f"{API}/doctors/me/verification-status", headers=auth(doctor["token"])).json()
        assert status["status"] == "info_required" and status["rejection_reason"] == "CNIC photo is blurry"
        assert status["can_resubmit"] is True
        entry = detail(client, admin, doctor["id"])["audit"][0]
        assert (entry["action"], entry["previous_status"], entry["new_status"], entry["reason"]) == (
            "info_requested", "pending", "info_required", "CNIC photo is blurry")
        assert entry["admin_id"] is not None and entry["at"]

    def test_info_required_doctor_resubmits(self, client, admin, doctor):
        for kind in ALL:
            upload(client, doctor["token"], kind)
        client.post(f"{API}/admin/doctors/{doctor['id']}/request-info",
                    headers=auth(admin["token"]), json={"reason": "Upload a clearer CNIC"})
        r = client.post(f"{API}/doctors/me/application/resubmit", headers=auth(doctor["token"]))
        assert r.status_code == 200 and r.json()["status"] == "pending"

    def test_suspend_hides_the_doctor_and_blocks_accepting_appointments(
            self, client, admin, doctor, db_session):
        go_live(client, admin, doctor)
        from app.models.appointment import Appointment, AppointmentStatus, ConsultType
        from app.models.user import User, UserRole
        from app.core.security import hash_password

        patient = User(email="p@example.com", password_hash=hash_password("x"),
                       role=UserRole.PATIENT, full_name="Pat")
        db_session.add(patient)
        db_session.commit()
        start = datetime.now(UTC) + timedelta(days=2)
        appointment = Appointment(patient_id=patient.id, doctor_id=doctor["id"],
                                  scheduled_start=start, scheduled_end=start + timedelta(minutes=30),
                                  consult_type=ConsultType.IN_PERSON, status=AppointmentStatus.PENDING)
        db_session.add(appointment)
        db_session.commit()

        client.post(f"{API}/admin/doctors/{doctor['id']}/suspend", headers=auth(admin["token"]),
                    json={"reason": "Complaint under investigation"})
        assert client.get(f"{API}/doctors").json()["total"] == 0
        r = client.patch(f"{API}/appointments/{appointment.id}/status",
                         headers=auth(doctor["token"]), json={"status": "confirmed"})
        assert r.status_code == 403

    def test_recheck_that_fails_takes_a_live_doctor_offline(self, client, admin, doctor):
        go_live(client, admin, doctor)
        pass_pmdc(client, admin, doctor["id"], registration_status="suspended")
        assert detail(client, admin, doctor["id"])["status"] == "suspended"
        assert client.get(f"{API}/doctors").json()["total"] == 0

    def test_recheck_that_passes_keeps_them_live(self, client, admin, doctor):
        go_live(client, admin, doctor)
        pass_pmdc(client, admin, doctor["id"])
        assert detail(client, admin, doctor["id"])["status"] == "active"

    def test_expired_registration_date_hides_the_doctor(self, client, admin, doctor, db_session):
        go_live(client, admin, doctor)
        from app.models.user import DoctorProfile
        profile = db_session.get(DoctorProfile, doctor["id"])
        profile.pmdc_valid_until = date.today() - timedelta(days=1)
        db_session.commit()
        assert client.get(f"{API}/doctors").json()["total"] == 0
        status = client.get(f"{API}/doctors/me/verification-status", headers=auth(doctor["token"])).json()
        assert status["status"] == "expired"

    def test_admin_actions_are_admin_only(self, client, doctor):
        for action in ("approve", "start-review"):
            assert client.post(f"{API}/admin/doctors/{doctor['id']}/{action}",
                               headers=auth(doctor["token"])).status_code == 403
        assert client.post(f"{API}/admin/doctors/{doctor['id']}/pmdc-check",
                           headers=auth(doctor["token"]), json=PASS_CHECK).status_code == 403
        assert client.post(f"{API}/admin/doctors/{doctor['id']}/approve").status_code == 401

    def test_filters(self, client, admin, doctor):
        for name in ("pending", "info_required", "suspended", "expired", "active", "all"):
            assert client.get(f"{API}/admin/doctors?status={name}",
                              headers=auth(admin["token"])).status_code == 200
        pending = client.get(f"{API}/admin/doctors?status=pending", headers=auth(admin["token"])).json()
        assert [d["id"] for d in pending] == [doctor["id"]]


class TestProfile:
    def test_get_my_profile(self, client, doctor):
        me = client.get(f"{API}/doctors/me", headers=auth(doctor["token"])).json()
        assert me["status"] == "pending" and me["public_id"] and me["license_number"] == "PMDC-12345"
        assert me["email_verified"] is False and me["consultation_type"] == "both"

    def test_fee_hours_and_clinic_edits_do_not_restart_verification(self, client, admin, doctor):
        go_live(client, admin, doctor)
        r = client.put(f"{API}/doctors/me", headers=auth(doctor["token"]), json={
            "consultation_fee": "3000", "bio": "New bio", "hospital_name": "Other Clinic"})
        assert r.status_code == 200 and r.json()["reverification_triggered"] is False
        client.put(f"{API}/doctors/me/availability", headers=auth(doctor["token"]), json={"entries": [
            {"weekday": 2, "start_time": "10:00:00", "end_time": "12:00:00",
             "slot_minutes": 20, "consult_type": "both"}]})
        assert detail(client, admin, doctor["id"])["status"] == "active"
        assert client.get(f"{API}/doctors").json()["total"] == 1

    @pytest.mark.parametrize("change", [
        {"full_name": "Dr Sana Bibi Rehman"}, {"license_number": "PMDC-99999"},
        {"university": "Karachi Medical College"}, {"graduation_year": 2011},
        {"postgraduate_qualifications": "FCPS Cardiology, MRCP"}, {"specialty": "neurology"},
    ])
    def test_sensitive_changes_send_a_live_doctor_back_to_review(self, client, admin, doctor, change):
        go_live(client, admin, doctor)
        r = client.put(f"{API}/doctors/me", headers=auth(doctor["token"]), json=change)
        assert r.status_code == 200 and r.json()["reverification_triggered"] is True
        assert r.json()["status"] == "under_review" and r.json()["reverify_reason"]
        assert client.get(f"{API}/doctors").json()["total"] == 0
        # And they cannot come back without a fresh PMDC check.
        assert client.post(f"{API}/admin/doctors/{doctor['id']}/approve",
                           headers=auth(admin["token"])).status_code == 409

    def test_duplicate_pmdc_number_is_refused(self, client, admin, doctor, doctor_payload):
        client.post(f"{API}/auth/register", json={
            **doctor_payload, "email": "b@example.com", "license_number": "TAKEN-1",
            "cnic": "42101-7654321-1"})
        r = client.put(f"{API}/doctors/me", headers=auth(doctor["token"]), json={"license_number": "TAKEN-1"})
        assert r.status_code == 409

    def test_is_verified_cannot_be_set_by_the_doctor(self, client, doctor):
        r = client.put(f"{API}/doctors/me", headers=auth(doctor["token"]),
                       json={"is_verified": True, "application_status": "active"})
        assert r.status_code == 200 and r.json()["status"] == "pending"

    def test_schedule_validation_on_update(self, client, doctor):
        bad = {"entries": [
            {"weekday": 0, "start_time": "09:00:00", "end_time": "12:00:00", "consult_type": "both"},
            {"weekday": 0, "start_time": "11:00:00", "end_time": "13:00:00", "consult_type": "both"}]}
        assert client.put(f"{API}/doctors/me/availability", headers=auth(doctor["token"]),
                          json=bad).status_code == 422

    def test_doctor_only_ever_edits_their_own_profile(self, client, doctor, doctor_payload):
        other = client.post(f"{API}/auth/register", json={
            **doctor_payload, "email": "b@example.com", "license_number": "B-1",
            "cnic": "42101-7654321-1"}).json()
        client.put(f"{API}/doctors/me", headers=auth(other["access_token"]), json={"bio": "Mine"})
        mine = client.get(f"{API}/doctors/me", headers=auth(doctor["token"])).json()
        assert mine["bio"] is None

    def test_patient_cannot_use_doctor_profile_routes(self, client, patient_payload):
        token = client.post(f"{API}/auth/register", json=patient_payload).json()["access_token"]
        assert client.get(f"{API}/doctors/me", headers=auth(token)).status_code == 403
        assert client.put(f"{API}/doctors/me", headers=auth(token), json={"bio": "x"}).status_code == 403


class TestDocumentPrivacy:
    def test_public_and_patients_cannot_read_documents(self, client, admin, doctor, patient_payload):
        upload(client, doctor["token"], "cnic_front")
        url = f"{API}/admin/doctors/{doctor['id']}/documents/cnic_front"
        assert client.get(url).status_code == 401
        token = client.post(f"{API}/auth/register", json=patient_payload).json()["access_token"]
        assert client.get(url, headers=auth(token)).status_code == 403
        assert client.get(f"{API}/doctors/me/documents/cnic_front", headers=auth(token)).status_code == 403
        assert client.get(url, headers=auth(admin["token"])).status_code == 200


class TestAccountSecurity:
    def test_doctor_login_page_rejects_a_patient_account(self, client, patient_payload):
        client.post(f"{API}/auth/register", json=patient_payload)
        r = client.post(f"{API}/auth/login", json={
            "email": patient_payload["email"], "password": patient_payload["password"],
            "expect_role": "doctor"})
        assert r.status_code == 403

    def test_doctor_logs_in_and_keeps_their_status(self, client, doctor, doctor_payload):
        r = client.post(f"{API}/auth/login", json={
            "email": doctor_payload["email"], "password": doctor_payload["password"],
            "expect_role": "doctor"})
        assert r.status_code == 200
        assert r.json()["user"]["doctor_profile"]["application_status"] == "pending"

    def test_passwords_are_hashed(self, doctor, db_session, doctor_payload):
        from app.models.user import User
        user = db_session.get(User, doctor["id"])
        assert doctor_payload["password"] not in user.password_hash
        assert user.password_hash.startswith("$2")

    def test_email_verification_flow(self, client, doctor):
        link = doctor["body"]["dev_verification_link"]
        # Development without SMTP shows the link so the flow can be tried.
        assert link and "token=" in link
        token = link.split("token=")[1]
        assert client.post(f"{API}/auth/email/verify", json={"token": "wrong-token-value"}).status_code == 400
        assert client.post(f"{API}/auth/email/verify", json={"token": token}).status_code == 200
        assert client.post(f"{API}/auth/email/verify", json={"token": token}).status_code == 400  # single use
        me = client.get(f"{API}/auth/me", headers=auth(doctor["token"])).json()
        assert me["email_verified_at"] is not None

    def test_password_reset_flow(self, client, dev_mode, doctor, doctor_payload):
        # Same reply whether or not the email exists.
        unknown = client.post(f"{API}/auth/password/forgot", json={"email": "nobody@example.com"}).json()
        known = client.post(f"{API}/auth/password/forgot", json={"email": doctor_payload["email"]}).json()
        assert unknown["message"] == known["message"] and unknown["dev_reset_link"] is None
        token = known["dev_reset_link"].split("token=")[1]
        assert client.post(f"{API}/auth/password/reset", json={
            "token": token, "new_password": "12345678"}).status_code == 422
        assert client.post(f"{API}/auth/password/reset", json={
            "token": token, "new_password": "BrandNew123"}).status_code == 200
        assert client.post(f"{API}/auth/password/reset", json={
            "token": token, "new_password": "BrandNew456"}).status_code == 400
        ok = client.post(f"{API}/auth/login", json={
            "email": doctor_payload["email"], "password": "BrandNew123"})
        assert ok.status_code == 200
        old = client.post(f"{API}/auth/login", json={
            "email": doctor_payload["email"], "password": doctor_payload["password"]})
        assert old.status_code == 401

    def test_phone_otp_is_reported_unavailable_without_a_provider(self, client, doctor):
        assert client.get(f"{API}/auth/phone/status", headers=auth(doctor["token"])).json()["available"] is False
        assert client.post(f"{API}/auth/phone/send-otp", headers=auth(doctor["token"])).status_code == 503

    def test_phone_otp_flow_with_a_provider(self, client, doctor, monkeypatch):
        from app.services import mail_service, token_service
        sent = {}
        monkeypatch.setattr(mail_service, "sms_configured", lambda: True)
        monkeypatch.setattr(mail_service, "send_sms", lambda to, text: sent.update(text=text) or True)
        assert client.post(f"{API}/auth/phone/send-otp", headers=auth(doctor["token"])).status_code == 200
        code = sent["text"].split("code is ")[1][:6]
        wrong = "000000" if code != "000000" else "111111"
        assert client.post(f"{API}/auth/phone/verify-otp", headers=auth(doctor["token"]),
                           json={"code": wrong}).status_code == 400
        assert client.post(f"{API}/auth/phone/verify-otp", headers=auth(doctor["token"]),
                           json={"code": code}).status_code == 200
        me = client.get(f"{API}/auth/me", headers=auth(doctor["token"])).json()
        assert me["phone_verified_at"] is not None

    def test_otp_locks_after_too_many_wrong_guesses(self, client, doctor, monkeypatch):
        from app.services import mail_service
        sent = {}
        monkeypatch.setattr(mail_service, "sms_configured", lambda: True)
        monkeypatch.setattr(mail_service, "send_sms", lambda to, text: sent.update(text=text) or True)
        client.post(f"{API}/auth/phone/send-otp", headers=auth(doctor["token"]))
        code = sent["text"].split("code is ")[1][:6]
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(5):
            client.post(f"{API}/auth/phone/verify-otp", headers=auth(doctor["token"]), json={"code": wrong})
        assert client.post(f"{API}/auth/phone/verify-otp", headers=auth(doctor["token"]),
                           json={"code": code}).status_code == 400

    def test_rate_limit_blocks_login_floods(self, client, monkeypatch, doctor_payload):
        from app.core import ratelimit
        from app.core.config import get_settings
        monkeypatch.setattr(get_settings(), "RATE_LIMIT_ENABLED", True)
        ratelimit.reset()
        codes = [client.post(f"{API}/auth/login", json={
            "email": "a@example.com", "password": "wrong"}).status_code for _ in range(17)]
        ratelimit.reset()
        assert 429 in codes and codes[0] == 401

    def test_notifications_are_private(self, client, admin, doctor, patient_payload):
        token = client.post(f"{API}/auth/register", json=patient_payload).json()["access_token"]
        assert client.get(f"{API}/notifications", headers=auth(token)).json()["items"] == []
        mine = client.get(f"{API}/notifications", headers=auth(doctor["token"])).json()["items"][0]
        client.post(f"{API}/notifications/{mine['id']}/read", headers=auth(token))
        assert client.get(f"{API}/notifications", headers=auth(doctor["token"])).json()["unread"] == 1
        client.post(f"{API}/notifications/{mine['id']}/read", headers=auth(doctor["token"]))
        assert client.get(f"{API}/notifications", headers=auth(doctor["token"])).json()["unread"] == 0


class TestReviews:
    def test_patient_rates_after_a_completed_appointment_only(self, client, admin, doctor, db_session):
        go_live(client, admin, doctor)
        from app.core.security import hash_password
        from app.models.appointment import Appointment, AppointmentStatus, ConsultType
        from app.models.user import User, UserRole

        patient = User(email="r@example.com", password_hash=hash_password("Patient123"),
                       role=UserRole.PATIENT, full_name="Rabia Khan")
        db_session.add(patient)
        db_session.commit()
        start = datetime.now(UTC) - timedelta(days=1)
        appointment = Appointment(patient_id=patient.id, doctor_id=doctor["id"], scheduled_start=start,
                                  scheduled_end=start + timedelta(minutes=30),
                                  consult_type=ConsultType.ONLINE, status=AppointmentStatus.CONFIRMED)
        db_session.add(appointment)
        db_session.commit()
        token = client.post(f"{API}/auth/login", json={
            "email": "r@example.com", "password": "Patient123"}).json()["access_token"]

        url = f"{API}/appointments/{appointment.id}/review"
        assert client.post(url, headers=auth(token), json={"rating": 5}).status_code == 409
        appointment.status = AppointmentStatus.COMPLETED
        db_session.commit()
        assert client.post(url, headers=auth(token), json={"rating": 6}).status_code == 422
        assert client.post(url, headers=auth(token), json={"rating": 5, "comment": "Kind"}).status_code == 201
        assert client.post(url, headers=auth(token), json={"rating": 1}).status_code == 409

        reviews = client.get(f"{API}/doctors/{doctor['id']}/reviews").json()
        assert reviews["average"] == 5 and reviews["count"] == 1
        assert reviews["items"][0]["patient"] == "Rabia"  # first name only
        found = client.get(f"{API}/doctors").json()["items"][0]
        assert found["rating_average"] == 5 and found["rating_count"] == 1

    def test_cannot_rate_someone_elses_appointment(self, client, admin, doctor, patient_payload):
        token = client.post(f"{API}/auth/register", json=patient_payload).json()["access_token"]
        assert client.post(f"{API}/appointments/9999/review", headers=auth(token),
                           json={"rating": 5}).status_code == 404

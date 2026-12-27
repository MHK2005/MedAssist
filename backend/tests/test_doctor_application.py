"""Doctor application: identity, encrypted storage, documents, review flow."""

import pytest

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
PDF = b"%PDF-1.4\n" + b"0" * 64
ALL = ("cnic_front", "cnic_back", "pmdc_certificate", "degree", "profile_picture",
       "specialization_certificate")


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def upload(client, token, kind, data=PNG, name=None):
    return client.post(f"/api/v1/doctors/me/documents/{kind}", headers=auth(token),
                       files={"file": (name or f"{kind}.png", data, "application/octet-stream")})


@pytest.fixture
def doctor(client, doctor_payload):
    body = client.post("/api/v1/auth/register", json=doctor_payload).json()
    return {"id": body["user"]["id"], "token": body["access_token"]}


@pytest.fixture
def admin(client, db_session):
    from app.core.security import hash_password
    from app.models.user import User, UserRole

    db_session.add(User(email="admin@example.com", password_hash=hash_password("adminpass1"),
                        role=UserRole.ADMIN, full_name="Admin"))
    db_session.commit()
    token = client.post("/api/v1/auth/login", json={
        "email": "admin@example.com", "password": "adminpass1"}).json()["access_token"]
    return {"token": token}


def set_status(client, admin, doctor_id, status, reason=None):
    return client.patch(f"/api/v1/admin/doctors/{doctor_id}/status", headers=auth(admin["token"]),
                        json={"status": status, "reason": reason})


PASS_CHECK = {
    "registration_status": "valid", "official_name": "Sana Rehman",
    "qualifications_confirmed": True, "specialty_confirmed": True, "identity_reviewed": True,
    "evidence_reference": "PMDC register lookup, 27 Dec",
}


def pass_pmdc(client, admin, doctor_id, **overrides):
    return client.post(f"/api/v1/admin/doctors/{doctor_id}/pmdc-check",
                       headers={"Authorization": f"Bearer {admin['token']}"},
                       json={**PASS_CHECK, **overrides})


class TestRegistration:
    @pytest.mark.parametrize("field", ["cnic", "degree", "university", "graduation_year", "phone"])
    def test_mandatory_fields_are_required(self, client, doctor_payload, field):
        payload = {k: v for k, v in doctor_payload.items() if k != field}
        assert client.post("/api/v1/auth/register", json=payload).status_code == 422

    def test_cnic_must_have_13_digits(self, client, doctor_payload):
        r = client.post("/api/v1/auth/register", json={**doctor_payload, "cnic": "1234"})
        assert r.status_code == 422

    def test_graduation_year_cannot_be_in_the_future(self, client, doctor_payload):
        r = client.post("/api/v1/auth/register", json={**doctor_payload, "graduation_year": 2999})
        assert r.status_code == 422

    def test_degree_must_be_mbbs_or_bds(self, client, doctor_payload):
        r = client.post("/api/v1/auth/register", json={**doctor_payload, "degree": "BSc"})
        assert r.status_code == 422

    def test_one_cnic_one_doctor(self, client, doctor_payload):
        client.post("/api/v1/auth/register", json=doctor_payload)
        r = client.post("/api/v1/auth/register", json={
            **doctor_payload, "email": "x@example.com", "license_number": "OTHER-9",
            "cnic": "42101 1234567 1"})
        assert r.status_code == 409

    def test_cnic_is_encrypted_and_never_returned_in_full(self, client, doctor_payload, db_session):
        body = client.post("/api/v1/auth/register", json=doctor_payload).json()
        assert "4210112345671" not in str(body)
        assert body["user"]["doctor_profile"]["cnic_last4"] == "5671"

        from app.models.user import DoctorProfile
        profile = db_session.get(DoctorProfile, body["user"]["id"])
        assert "4210112345671" not in profile.cnic_encrypted
        assert profile.application_status.value == "pending"
        assert profile.is_verified is False


class TestDocuments:
    def test_missing_list_shrinks_as_documents_arrive(self, client, doctor):
        before = client.get("/api/v1/doctors/me/application", headers=auth(doctor["token"])).json()
        assert set(before["missing_documents"]) == set(ALL)

        upload(client, doctor["token"], "cnic_front")
        after = client.get("/api/v1/doctors/me/application", headers=auth(doctor["token"])).json()
        assert "cnic_front" not in after["missing_documents"]
        assert after["complete"] is False

    def test_general_medicine_needs_no_specialization_certificate(self, client, doctor_payload):
        body = client.post("/api/v1/auth/register", json={
            **doctor_payload, "specialty": "general_medicine"}).json()
        status = client.get("/api/v1/doctors/me/application", headers=auth(body["access_token"])).json()
        assert "specialization_certificate" not in status["required_documents"]

    def test_file_type_is_checked_from_content(self, client, doctor):
        r = upload(client, doctor["token"], "cnic_front", data=b"MZ not an image", name="id.png")
        assert r.status_code == 422

    def test_profile_picture_must_be_an_image(self, client, doctor):
        assert upload(client, doctor["token"], "profile_picture", data=PDF).status_code == 422

    def test_files_are_encrypted_on_disk(self, client, doctor):
        upload(client, doctor["token"], "cnic_front")
        from app.services import record_service
        stored = list((record_service.upload_root() / "doctor_documents").rglob("*.enc"))
        assert stored and all(b"PNG" not in f.read_bytes() for f in stored)

    def test_owner_can_download_their_document(self, client, doctor):
        upload(client, doctor["token"], "cnic_front")
        r = client.get("/api/v1/doctors/me/documents/cnic_front", headers=auth(doctor["token"]))
        assert r.status_code == 200 and r.content == PNG

    def test_patient_cannot_use_doctor_document_routes(self, client, patient_payload):
        token = client.post("/api/v1/auth/register", json=patient_payload).json()["access_token"]
        assert upload(client, token, "cnic_front").status_code == 403


class TestReview:
    def test_cannot_review_an_incomplete_application(self, client, doctor, admin):
        r = set_status(client, admin, doctor["id"], "under_review")
        assert r.status_code == 409

    def test_full_path_to_active_makes_the_doctor_public(self, client, doctor, admin):
        for kind in ALL:
            upload(client, doctor["token"], kind)
        assert client.get("/api/v1/doctors").json()["total"] == 0

        assert set_status(client, admin, doctor["id"], "under_review").status_code == 200
        # No PMDC check recorded yet: approval is refused.
        assert set_status(client, admin, doctor["id"], "active").status_code == 409
        assert pass_pmdc(client, admin, doctor["id"]).status_code == 200
        assert client.get("/api/v1/doctors").json()["total"] == 0
        assert set_status(client, admin, doctor["id"], "active").status_code == 200
        assert client.get("/api/v1/doctors").json()["total"] == 1

    def test_steps_cannot_be_skipped(self, client, doctor, admin):
        for kind in ALL:
            upload(client, doctor["token"], kind)
        assert set_status(client, admin, doctor["id"], "active").status_code == 409

    def test_rejection_needs_a_reason_and_is_shown_to_the_doctor(self, client, doctor, admin):
        assert set_status(client, admin, doctor["id"], "rejected").status_code == 409
        assert set_status(client, admin, doctor["id"], "rejected",
                          "PMDC number not found").status_code == 200
        app = client.get("/api/v1/doctors/me/application", headers=auth(doctor["token"])).json()
        assert app["status"] == "rejected"
        assert app["rejection_reason"] == "PMDC number not found"

    def test_rejected_doctor_can_fix_and_resubmit(self, client, doctor, admin):
        set_status(client, admin, doctor["id"], "rejected", "Blurry CNIC photo")
        assert client.post("/api/v1/doctors/me/application/resubmit",
                           headers=auth(doctor["token"])).status_code == 409  # still incomplete
        for kind in ALL:
            upload(client, doctor["token"], kind)
        r = client.post("/api/v1/doctors/me/application/resubmit", headers=auth(doctor["token"]))
        assert r.status_code == 200 and r.json()["status"] == "pending"

    def test_replacing_cnic_on_an_active_doctor_hides_them_until_rechecked(
            self, client, doctor, admin):
        for kind in ALL:
            upload(client, doctor["token"], kind)
        set_status(client, admin, doctor["id"], "under_review")
        pass_pmdc(client, admin, doctor["id"])
        set_status(client, admin, doctor["id"], "active")
        assert client.get("/api/v1/doctors").json()["total"] == 1

        upload(client, doctor["token"], "cnic_front")

        assert client.get("/api/v1/doctors").json()["total"] == 0
        app = client.get("/api/v1/doctors/me/application", headers=auth(doctor["token"])).json()
        assert app["status"] == "under_review"

    def test_degree_is_locked_after_verification(self, client, doctor, admin):
        for kind in ALL:
            upload(client, doctor["token"], kind)
        set_status(client, admin, doctor["id"], "under_review")
        pass_pmdc(client, admin, doctor["id"])
        set_status(client, admin, doctor["id"], "verified")
        assert upload(client, doctor["token"], "degree").status_code == 422

    def test_specialty_change_on_a_pending_doctor_is_allowed_but_logged(self, client, doctor):
        r = client.patch("/api/v1/doctors/me", headers=auth(doctor["token"]),
                         json={"specialty": "neurology"})
        assert r.status_code == 200 and r.json()["specialty"] == "neurology"
        assert r.json()["sensitive_fields_changed"] == ["specialty"]

    def test_optional_fields_stay_editable(self, client, doctor):
        r = client.patch("/api/v1/doctors/me", headers=auth(doctor["token"]),
                         json={"hospital_name": "Aga Khan", "languages": "Urdu, English"})
        assert r.status_code == 200 and r.json()["hospital_name"] == "Aga Khan"


class TestAdminAccess:
    def test_admin_sees_full_cnic_and_documents(self, client, doctor, admin):
        upload(client, doctor["token"], "cnic_front")
        detail = client.get(f"/api/v1/admin/doctors/{doctor['id']}",
                            headers=auth(admin["token"])).json()
        assert detail["cnic"] == "4210112345671"
        doc = client.get(f"/api/v1/admin/doctors/{doctor['id']}/documents/cnic_front",
                         headers=auth(admin["token"]))
        assert doc.status_code == 200 and doc.content == PNG

    def test_listing_never_contains_the_full_cnic(self, client, doctor, admin):
        body = client.get("/api/v1/admin/doctors", headers=auth(admin["token"])).text
        assert "4210112345671" not in body and "5671" in body

    def test_other_doctors_and_patients_cannot_open_admin_routes(self, client, doctor):
        assert client.get(f"/api/v1/admin/doctors/{doctor['id']}",
                          headers=auth(doctor["token"])).status_code == 403
        assert client.get("/api/v1/admin/doctors").status_code == 401

    def test_pending_doctors_stay_out_of_public_photo(self, client, doctor):
        upload(client, doctor["token"], "profile_picture")
        assert client.get(f"/api/v1/doctors/{doctor['id']}/photo").status_code == 404

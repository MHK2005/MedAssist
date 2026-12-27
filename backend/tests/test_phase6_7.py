"""Video room access, linked assessments, medical records and admin."""

from datetime import UTC, datetime, timedelta

import pytest

PDF = b"%PDF-1.4\n% fake pdf body for tests\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def register(client, payload):
    return client.post("/api/v1/auth/register", json=payload).json()


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def upload_all_documents(client, token):
    for kind in ("cnic_front", "cnic_back", "pmdc_certificate", "degree",
                 "profile_picture", "specialization_certificate"):
        r = client.post(f"/api/v1/doctors/me/documents/{kind}",
                        headers={"Authorization": f"Bearer {token}"},
                        files={"file": (f"{kind}.png", PNG, "image/png")})
        assert r.status_code == 201, r.text


@pytest.fixture
def people(client, patient_payload, doctor_payload):
    patient = register(client, patient_payload)
    other = register(client, {**patient_payload, "email": "other@example.com"})
    doctor = register(client, doctor_payload)
    stranger = register(client, {**doctor_payload, "email": "dr2@example.com",
                                 "license_number": "OTHER-1",
                                 "cnic": "42101-7654321-9"})
    return {
        "patient": (patient["user"]["id"], patient["access_token"]),
        "other": (other["user"]["id"], other["access_token"]),
        "doctor": (doctor["user"]["id"], doctor["access_token"]),
        "stranger": (stranger["user"]["id"], stranger["access_token"]),
    }


@pytest.fixture
def appointment_now(people, db_session):
    """A confirmed online appointment starting five minutes from now."""
    from app.models.appointment import (
        Appointment, AppointmentStatus, ConsultType, generate_room_name,
    )

    start = datetime.now(UTC) + timedelta(minutes=5)
    appt = Appointment(
        patient_id=people["patient"][0], doctor_id=people["doctor"][0],
        scheduled_start=start, scheduled_end=start + timedelta(minutes=30),
        consult_type=ConsultType.ONLINE, status=AppointmentStatus.CONFIRMED,
        video_room_name=generate_room_name(),
    )
    db_session.add(appt)
    db_session.commit()
    return appt.id


class TestVideoRoom:
    def test_both_participants_get_the_same_room(self, client, people, appointment_now):
        p = client.post(f"/api/v1/consultations/{appointment_now}/room",
                        headers=auth(people["patient"][1])).json()
        d = client.post(f"/api/v1/consultations/{appointment_now}/room",
                        headers=auth(people["doctor"][1])).json()

        assert p["room_name"] == d["room_name"]
        assert p["role"] == "patient" and d["role"] == "doctor"
        assert len(p["room_name"]) >= 24

    def test_a_stranger_cannot_get_the_room(self, client, people, appointment_now):
        for who in ("other", "stranger"):
            response = client.post(f"/api/v1/consultations/{appointment_now}/room",
                                   headers=auth(people[who][1]))
            assert response.status_code == 404

    def test_room_is_closed_outside_the_window(self, client, people, appointment_now, db_session):
        from app.models.appointment import Appointment

        appt = db_session.get(Appointment, appointment_now)
        appt.scheduled_start = datetime.now(UTC) + timedelta(hours=5)
        db_session.commit()

        response = client.post(f"/api/v1/consultations/{appointment_now}/room",
                               headers=auth(people["patient"][1]))
        assert response.status_code == 403

    def test_unconfirmed_appointment_has_no_room(self, client, people, appointment_now, db_session):
        from app.models.appointment import Appointment, AppointmentStatus

        db_session.get(Appointment, appointment_now).status = AppointmentStatus.PENDING
        db_session.commit()

        response = client.post(f"/api/v1/consultations/{appointment_now}/room",
                               headers=auth(people["patient"][1]))
        assert response.status_code == 403

    def test_only_the_doctor_writes_notes(self, client, people, appointment_now):
        client.post(f"/api/v1/consultations/{appointment_now}/end",
                    headers=auth(people["patient"][1]), json={"doctor_notes": "patient wrote this"})
        body = client.post(f"/api/v1/consultations/{appointment_now}/end",
                           headers=auth(people["doctor"][1]), json={"doctor_notes": "Follow up in a week"}).json()

        assert body["doctor_notes"] == "Follow up in a week"
        assert body["ended_at"] is not None


class TestLinkedAssessment:
    def test_doctor_sees_the_transcript(self, client, people, appointment_now, db_session):
        from app.models.appointment import Appointment
        from seeds.demo_knowledge_base import main as seed

        seed()
        token = people["patient"][1]
        sid = client.post("/api/v1/diagnosis/sessions", headers=auth(token)).json()["session_id"]
        client.post(f"/api/v1/diagnosis/sessions/{sid}/messages", headers=auth(token),
                    json={"content": "fever and cough"})
        db_session.get(Appointment, appointment_now).diagnosis_session_id = sid
        db_session.commit()

        body = client.get(f"/api/v1/appointments/{appointment_now}/assessment",
                          headers=auth(people["doctor"][1])).json()

        assert len(body["transcript"]) >= 3
        assert "Fever" in body["collected"]

    def test_patient_cannot_use_the_doctor_view(self, client, people, appointment_now):
        response = client.get(f"/api/v1/appointments/{appointment_now}/assessment",
                              headers=auth(people["patient"][1]))
        assert response.status_code == 404


class TestRecords:
    def upload(self, client, token, content=PDF, name="report.pdf", title="Blood test"):
        return client.post(
            "/api/v1/records", headers=auth(token),
            data={"title": title, "record_type": "lab_report"},
            files={"file": (name, content, "application/pdf")},
        )

    def test_patient_uploads_and_downloads(self, client, people):
        record = self.upload(client, people["patient"][1]).json()
        response = client.get(f"/api/v1/records/{record['id']}/download",
                              headers=auth(people["patient"][1]))

        assert response.status_code == 200
        assert response.content == PDF

    def test_file_type_is_checked_from_content_not_name(self, client, people):
        response = self.upload(client, people["patient"][1], content=b"MZ not really a pdf",
                               name="looks_fine.pdf")
        assert response.status_code == 422

    def test_png_is_accepted(self, client, people):
        response = self.upload(client, people["patient"][1], content=PNG, name="scan.png")
        assert response.status_code == 201
        assert response.json()["mime_type"] == "image/png"

    def test_path_in_filename_is_neutralised(self, client, people):
        body = self.upload(client, people["patient"][1], name="../../app/main.pdf").json()
        assert body["original_filename"] == "main.pdf"

    def test_another_patient_cannot_download(self, client, people):
        record = self.upload(client, people["patient"][1]).json()
        response = client.get(f"/api/v1/records/{record['id']}/download",
                              headers=auth(people["other"][1]))
        assert response.status_code == 404

    def test_doctor_needs_a_shared_appointment(self, client, people, appointment_now):
        record = self.upload(client, people["patient"][1]).json()

        own = client.get(f"/api/v1/records/{record['id']}/download",
                         headers=auth(people["doctor"][1]))
        stranger = client.get(f"/api/v1/records/{record['id']}/download",
                              headers=auth(people["stranger"][1]))

        assert own.status_code == 200
        assert stranger.status_code == 404

    def test_doctor_lists_a_patients_records(self, client, people, appointment_now):
        self.upload(client, people["patient"][1])
        mine = client.get(f"/api/v1/records/patient/{people['patient'][0]}",
                          headers=auth(people["doctor"][1]))
        theirs = client.get(f"/api/v1/records/patient/{people['patient'][0]}",
                            headers=auth(people["stranger"][1]))

        assert len(mine.json()) == 1
        assert theirs.status_code == 404

    def test_patient_deletes_own_record(self, client, people):
        record = self.upload(client, people["patient"][1]).json()

        assert client.delete(f"/api/v1/records/{record['id']}",
                             headers=auth(people["other"][1])).status_code == 404
        assert client.delete(f"/api/v1/records/{record['id']}",
                             headers=auth(people["patient"][1])).status_code == 204


class TestAdmin:
    @pytest.fixture
    def admin_token(self, client, db_session):
        from app.core.security import hash_password
        from app.models.user import User, UserRole

        db_session.add(User(email="admin@example.com", password_hash=hash_password("adminpass1"),
                            role=UserRole.ADMIN, full_name="Admin"))
        db_session.commit()
        return client.post("/api/v1/auth/login", json={
            "email": "admin@example.com", "password": "adminpass1"}).json()["access_token"]

    def test_admin_sees_stats(self, client, people, admin_token):
        body = client.get("/api/v1/admin/stats", headers=auth(admin_token)).json()

        assert body["patients"] == 2
        assert body["doctors_pending_verification"] == 2

    def test_non_admins_are_refused(self, client, people):
        for who in ("patient", "doctor"):
            assert client.get("/api/v1/admin/stats",
                              headers=auth(people[who][1])).status_code == 403

    def test_verifying_a_doctor_makes_them_searchable(self, client, people, admin_token):
        assert client.get("/api/v1/doctors").json()["total"] == 0

        doctor_id = people["doctor"][0]
        # Not searchable while the application is only registered.
        assert client.get("/api/v1/doctors").json()["total"] == 0

        # Incomplete applications cannot be taken through review.
        refused = client.patch(f"/api/v1/admin/doctors/{doctor_id}/status",
                               headers=auth(admin_token), json={"status": "under_review"})
        assert refused.status_code == 409
        assert "cnic_front" in refused.json()["detail"]["missing_documents"]

        upload_all_documents(client, people["doctor"][1])
        r = client.patch(f"/api/v1/admin/doctors/{doctor_id}/status",
                         headers=auth(admin_token), json={"status": "under_review"})
        assert r.status_code == 200
        # Approval needs a passed PMDC check, recorded by an admin.
        assert client.patch(f"/api/v1/admin/doctors/{doctor_id}/status", headers=auth(admin_token),
                            json={"status": "active"}).status_code == 409
        name = client.get(f"/api/v1/admin/doctors/{doctor_id}", headers=auth(admin_token)).json()["full_name"]
        client.post(f"/api/v1/admin/doctors/{doctor_id}/pmdc-check", headers=auth(admin_token), json={
            "registration_status": "valid", "official_name": name,
            "qualifications_confirmed": True, "specialty_confirmed": True,
            "identity_reviewed": True, "evidence_reference": "PMDC lookup"})
        assert client.get("/api/v1/doctors").json()["total"] == 0

        client.patch(f"/api/v1/admin/doctors/{doctor_id}/status",
                     headers=auth(admin_token), json={"status": "active"})

        assert client.get("/api/v1/doctors").json()["total"] == 1

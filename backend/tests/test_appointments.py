"""Booking tests.

The tests that matter are the double booking race, the slot validation,
and who is allowed to change a status. A booking that succeeds is easy.
"""

from datetime import datetime, time, timedelta

import pytest

from app.services.availability_service import clinic_tz, local_today


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def register(client, payload):
    return client.post("/api/v1/auth/register", json=payload).json()


@pytest.fixture
def doctor(client, doctor_payload, db_session):
    body = register(client, doctor_payload)
    doctor_id = body["user"]["id"]

    from app.models.user import DoctorProfile

    profile = db_session.get(DoctorProfile, doctor_id)
    profile.is_verified = True
    db_session.commit()

    client.put(
        "/api/v1/doctors/me/availability",
        headers=auth(body["access_token"]),
        json={
            "entries": [
                {
                    "weekday": day,
                    "start_time": "09:00:00",
                    "end_time": "13:00:00",
                    "slot_minutes": 30,
                    "consult_type": "both",
                }
                for day in range(7)
            ]
        },
    )
    return {"id": doctor_id, "token": body["access_token"]}


@pytest.fixture
def patient(client, patient_payload):
    body = register(client, patient_payload)
    return {"id": body["user"]["id"], "token": body["access_token"]}


@pytest.fixture
def other_patient(client, patient_payload):
    body = register(client, {**patient_payload, "email": "second@example.com"})
    return {"id": body["user"]["id"], "token": body["access_token"]}


def first_slot(client, doctor_id, consult_type="online"):
    on = (local_today() + timedelta(days=1))
    body = client.get(
        f"/api/v1/doctors/{doctor_id}/slots?date={on}&consult_type={consult_type}"
    ).json()
    return body["slots"][0]["start"]


def book(client, token, doctor_id, start, consult_type="online", **extra):
    return client.post(
        "/api/v1/appointments",
        headers=auth(token),
        json={
            "doctor_id": doctor_id,
            "scheduled_start": start,
            "consult_type": consult_type,
            **extra,
        },
    )


class TestBooking:
    def test_patient_can_book_an_offered_slot(self, client, doctor, patient):
        start = first_slot(client, doctor["id"])

        response = book(client, patient["token"], doctor["id"], start)

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["status"] == "pending"
        assert body["doctor_name"]
        assert body["fee_at_booking"] is not None

    def test_booked_slot_disappears_from_the_list(self, client, doctor, patient):
        on = (local_today() + timedelta(days=1))
        before = client.get(f"/api/v1/doctors/{doctor['id']}/slots?date={on}").json()["slots"]
        book(client, patient["token"], doctor["id"], before[0]["start"])
        after = client.get(f"/api/v1/doctors/{doctor['id']}/slots?date={on}").json()["slots"]

        assert len(after) < len(before)

    def test_double_booking_is_rejected(self, client, doctor, patient, other_patient):
        start = first_slot(client, doctor["id"])
        assert book(client, patient["token"], doctor["id"], start).status_code == 201

        second = book(client, other_patient["token"], doctor["id"], start)

        assert second.status_code == 409
        assert "another time" in second.json()["detail"].lower()

    def test_time_outside_the_template_is_rejected(self, client, doctor, patient):
        odd = datetime.combine(
            local_today() + timedelta(days=1), time(3, 17), tzinfo=clinic_tz()
        )

        response = book(client, patient["token"], doctor["id"], odd.isoformat())

        assert response.status_code == 422

    def test_past_time_is_rejected(self, client, doctor, patient):
        past = datetime.combine(
            local_today() - timedelta(days=2), time(9, 0), tzinfo=clinic_tz()
        )

        response = book(client, patient["token"], doctor["id"], past.isoformat())

        assert response.status_code == 422

    def test_booking_an_unverified_doctor_is_rejected(self, client, patient, doctor_payload):
        other = register(client, {**doctor_payload, "email": "unv@example.com",
                                  "license_number": "UNV-1",
                                  "cnic": "42101-7654321-9"})
        start = datetime.combine(
            local_today() + timedelta(days=1), time(9, 0), tzinfo=clinic_tz()
        )

        response = book(client, patient["token"], other["user"]["id"], start.isoformat())

        assert response.status_code == 404

    def test_doctor_cannot_book(self, client, doctor):
        start = first_slot(client, doctor["id"])

        assert book(client, doctor["token"], doctor["id"], start).status_code == 403

    def test_anonymous_cannot_book(self, client, doctor):
        start = first_slot(client, doctor["id"])

        response = client.post(
            "/api/v1/appointments",
            json={"doctor_id": doctor["id"], "scheduled_start": start, "consult_type": "online"},
        )
        assert response.status_code == 401


class TestDiagnosisHandoff:
    def test_own_assessment_is_attached(self, client, doctor, patient):
        from seeds.demo_knowledge_base import main as seed

        seed()
        session_id = client.post(
            "/api/v1/diagnosis/sessions", headers=auth(patient["token"])
        ).json()["session_id"]
        start = first_slot(client, doctor["id"])

        body = book(
            client, patient["token"], doctor["id"], start, diagnosis_session_id=session_id
        ).json()

        assert body["diagnosis_session_id"] == session_id

    def test_someone_elses_assessment_is_silently_dropped(
        self, client, doctor, patient, other_patient
    ):
        from seeds.demo_knowledge_base import main as seed

        seed()
        theirs = client.post(
            "/api/v1/diagnosis/sessions", headers=auth(other_patient["token"])
        ).json()["session_id"]
        start = first_slot(client, doctor["id"])

        body = book(
            client, patient["token"], doctor["id"], start, diagnosis_session_id=theirs
        ).json()

        assert body["diagnosis_session_id"] is None


class TestVisibility:
    def test_patient_sees_only_their_own(self, client, doctor, patient, other_patient):
        on = (local_today() + timedelta(days=1))
        slots = client.get(f"/api/v1/doctors/{doctor['id']}/slots?date={on}").json()["slots"]
        book(client, patient["token"], doctor["id"], slots[0]["start"])
        book(client, other_patient["token"], doctor["id"], slots[2]["start"])

        mine = client.get("/api/v1/appointments", headers=auth(patient["token"])).json()

        assert len(mine) == 1

    def test_doctor_sees_both(self, client, doctor, patient, other_patient):
        on = (local_today() + timedelta(days=1))
        slots = client.get(f"/api/v1/doctors/{doctor['id']}/slots?date={on}").json()["slots"]
        book(client, patient["token"], doctor["id"], slots[0]["start"])
        book(client, other_patient["token"], doctor["id"], slots[2]["start"])

        theirs = client.get("/api/v1/appointments", headers=auth(doctor["token"])).json()

        assert len(theirs) == 2

    def test_stranger_cannot_read_an_appointment(
        self, client, doctor, patient, other_patient
    ):
        start = first_slot(client, doctor["id"])
        appointment_id = book(client, patient["token"], doctor["id"], start).json()["id"]

        response = client.get(
            f"/api/v1/appointments/{appointment_id}", headers=auth(other_patient["token"])
        )

        assert response.status_code == 404


class TestLifecycle:
    def _booked(self, client, doctor, patient):
        start = first_slot(client, doctor["id"])
        return book(client, patient["token"], doctor["id"], start).json()["id"]

    def test_doctor_confirms(self, client, doctor, patient):
        appointment_id = self._booked(client, doctor, patient)

        body = client.patch(
            f"/api/v1/appointments/{appointment_id}/status",
            headers=auth(doctor["token"]),
            json={"status": "confirmed"},
        ).json()

        assert body["status"] == "confirmed"

    def test_patient_cannot_change_status(self, client, doctor, patient):
        appointment_id = self._booked(client, doctor, patient)

        response = client.patch(
            f"/api/v1/appointments/{appointment_id}/status",
            headers=auth(patient["token"]),
            json={"status": "completed"},
        )

        assert response.status_code == 403

    def test_pending_cannot_jump_to_completed(self, client, doctor, patient):
        appointment_id = self._booked(client, doctor, patient)

        response = client.patch(
            f"/api/v1/appointments/{appointment_id}/status",
            headers=auth(doctor["token"]),
            json={"status": "completed"},
        )

        assert response.status_code == 409

    def test_patient_can_cancel(self, client, doctor, patient):
        appointment_id = self._booked(client, doctor, patient)

        body = client.delete(
            f"/api/v1/appointments/{appointment_id}", headers=auth(patient["token"])
        ).json()

        assert body["status"] == "cancelled"

    def test_cancelling_frees_the_slot(self, client, doctor, patient, other_patient):
        start = first_slot(client, doctor["id"])
        appointment_id = book(client, patient["token"], doctor["id"], start).json()["id"]
        client.delete(f"/api/v1/appointments/{appointment_id}", headers=auth(patient["token"]))

        assert book(client, other_patient["token"], doctor["id"], start).status_code == 201

    def test_completed_cannot_be_cancelled(self, client, doctor, patient):
        appointment_id = self._booked(client, doctor, patient)
        for status in ("confirmed", "completed"):
            client.patch(
                f"/api/v1/appointments/{appointment_id}/status",
                headers=auth(doctor["token"]),
                json={"status": status},
            )

        response = client.delete(
            f"/api/v1/appointments/{appointment_id}", headers=auth(patient["token"])
        )

        assert response.status_code == 409


class TestVideoWindow:
    def test_future_online_appointment_is_not_joinable_yet(self, client, doctor, patient):
        start = first_slot(client, doctor["id"])
        appointment_id = book(client, patient["token"], doctor["id"], start).json()["id"]
        body = client.patch(
            f"/api/v1/appointments/{appointment_id}/status",
            headers=auth(doctor["token"]),
            json={"status": "confirmed"},
        ).json()

        assert body["can_join_video"] is False

    def test_in_person_appointment_is_never_joinable(self, client, doctor, patient):
        start = first_slot(client, doctor["id"], consult_type="in_person")
        body = book(
            client, patient["token"], doctor["id"], start, consult_type="in_person"
        ).json()

        assert body["can_join_video"] is False

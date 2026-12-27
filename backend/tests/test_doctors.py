"""Doctor directory, profile and availability tests."""

from datetime import timedelta

import pytest

from app.services.availability_service import local_today


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def register(client, payload):
    return client.post("/api/v1/auth/register", json=payload).json()


@pytest.fixture
def verified_doctor(client, doctor_payload, db_session):
    """A doctor who has been verified and has Monday to Friday hours."""
    body = register(client, doctor_payload)
    token = body["access_token"]
    doctor_id = body["user"]["id"]

    from app.models.user import DoctorProfile

    profile = db_session.get(DoctorProfile, doctor_id)
    profile.is_verified = True
    db_session.commit()

    client.put(
        "/api/v1/doctors/me/availability",
        headers=auth(token),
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
    return {"id": doctor_id, "token": token}


class TestSearch:
    def test_unverified_doctor_does_not_appear(self, client, doctor_payload):
        register(client, doctor_payload)

        body = client.get("/api/v1/doctors").json()

        assert body["total"] == 0

    def test_verified_doctor_appears(self, client, verified_doctor):
        body = client.get("/api/v1/doctors").json()

        assert body["total"] == 1
        assert body["items"][0]["is_verified"] is True

    def test_specialty_filter_narrows(self, client, verified_doctor):
        assert client.get("/api/v1/doctors?specialty=cardiology").json()["total"] == 1
        assert client.get("/api/v1/doctors?specialty=neurology").json()["total"] == 0

    def test_city_filter_is_case_insensitive(self, client, verified_doctor):
        assert client.get("/api/v1/doctors?city=karachi").json()["total"] == 1
        assert client.get("/api/v1/doctors?city=KARACHI").json()["total"] == 1

    def test_name_search(self, client, verified_doctor):
        assert client.get("/api/v1/doctors?q=rehman").json()["total"] == 1
        assert client.get("/api/v1/doctors?q=nobody").json()["total"] == 0

    def test_max_fee_filter(self, client, verified_doctor):
        assert client.get("/api/v1/doctors?max_fee=3000").json()["total"] == 1
        assert client.get("/api/v1/doctors?max_fee=1000").json()["total"] == 0

    def test_consult_type_reflects_availability(self, client, verified_doctor):
        body = client.get("/api/v1/doctors?consult_type=online").json()

        assert body["total"] == 1
        assert body["items"][0]["offers_online"] is True

    def test_search_needs_no_login(self, client, verified_doctor):
        assert client.get("/api/v1/doctors").status_code == 200

    def test_unverified_detail_is_404(self, client, doctor_payload):
        doctor_id = register(client, doctor_payload)["user"]["id"]

        assert client.get(f"/api/v1/doctors/{doctor_id}").status_code == 404


class TestProfile:
    def test_doctor_sees_own_unverified_profile(self, client, doctor_payload):
        token = register(client, doctor_payload)["access_token"]

        body = client.get("/api/v1/doctors/me", headers=auth(token)).json()

        assert body["is_verified"] is False

    def test_doctor_can_edit_own_profile(self, client, doctor_payload):
        token = register(client, doctor_payload)["access_token"]

        body = client.patch(
            "/api/v1/doctors/me", headers=auth(token), json={"bio": "Updated bio", "city": "Lahore"}
        ).json()

        assert body["bio"] == "Updated bio"
        assert body["city"] == "Lahore"

    def test_doctor_cannot_self_verify_through_the_profile_endpoint(self, client, doctor_payload):
        token = register(client, doctor_payload)["access_token"]

        body = client.patch(
            "/api/v1/doctors/me", headers=auth(token), json={"is_verified": True}
        ).json()

        assert body["is_verified"] is False

    def test_patient_cannot_use_doctor_endpoints(self, client, patient_payload):
        token = register(client, patient_payload)["access_token"]

        assert client.get("/api/v1/doctors/me", headers=auth(token)).status_code == 403
        assert (
            client.put(
                "/api/v1/doctors/me/availability", headers=auth(token), json={"entries": []}
            ).status_code
            == 403
        )


class TestAvailability:
    def test_replace_sets_the_whole_template(self, client, verified_doctor):
        body = client.put(
            "/api/v1/doctors/me/availability",
            headers=auth(verified_doctor["token"]),
            json={
                "entries": [
                    {
                        "weekday": 0,
                        "start_time": "10:00:00",
                        "end_time": "12:00:00",
                        "slot_minutes": 60,
                        "consult_type": "online",
                    }
                ]
            },
        ).json()

        assert len(body) == 1
        assert body[0]["slot_minutes"] == 60

    def test_backwards_time_range_is_rejected(self, client, verified_doctor):
        response = client.put(
            "/api/v1/doctors/me/availability",
            headers=auth(verified_doctor["token"]),
            json={
                "entries": [
                    {"weekday": 0, "start_time": "13:00:00", "end_time": "09:00:00"}
                ]
            },
        )

        assert response.status_code == 422


class TestSlots:
    def _tomorrow(self):
        return (local_today() + timedelta(days=1))

    def test_slots_are_generated_from_the_template(self, client, verified_doctor):
        body = client.get(
            f"/api/v1/doctors/{verified_doctor['id']}/slots?date={self._tomorrow()}"
        ).json()

        # 09:00 to 13:00 in 30 minute slots is 8 starts, offered as both
        # in_person and online, so 16 entries.
        assert len(body["slots"]) == 16

    def test_consult_type_filter_halves_the_list(self, client, verified_doctor):
        body = client.get(
            f"/api/v1/doctors/{verified_doctor['id']}/slots"
            f"?date={self._tomorrow()}&consult_type=online"
        ).json()

        assert len(body["slots"]) == 8
        assert all(slot["consult_type"] == "online" for slot in body["slots"])

    def test_past_date_is_rejected(self, client, verified_doctor):
        yesterday = (local_today() - timedelta(days=1))

        response = client.get(f"/api/v1/doctors/{verified_doctor['id']}/slots?date={yesterday}")

        assert response.status_code == 422

    def test_far_future_date_is_rejected(self, client, verified_doctor):
        far = (local_today() + timedelta(days=400))

        response = client.get(f"/api/v1/doctors/{verified_doctor['id']}/slots?date={far}")

        assert response.status_code == 422

    def test_day_with_no_template_returns_nothing(self, client, verified_doctor):
        client.put(
            "/api/v1/doctors/me/availability",
            headers=auth(verified_doctor["token"]),
            json={"entries": []},
        )

        body = client.get(
            f"/api/v1/doctors/{verified_doctor['id']}/slots?date={self._tomorrow()}"
        ).json()

        assert body["slots"] == []


class TestSpecialties:
    def test_specialty_list_is_served(self, client):
        body = client.get("/api/v1/doctors/specialties").json()

        assert len(body) == 15
        assert {"value": "cardiology", "label": "Cardiology"} in body

"""Authentication and role guard tests.

The tests that matter here are the negative ones. A registration that
works is easy; what needs proving is that a patient token cannot open a
doctor route and that a refresh token cannot be used as an access token.
"""


def register(client, payload):
    return client.post("/api/v1/auth/register", json=payload)


def token_for(client, payload):
    response = register(client, payload)
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


class TestRegistration:
    def test_patient_registration_returns_tokens_and_profile(self, client, patient_payload):
        response = register(client, patient_payload)

        assert response.status_code == 201
        body = response.json()
        assert body["token_type"] == "bearer"
        assert body["user"]["role"] == "patient"
        assert body["user"]["patient_profile"]["city"] == "Karachi"
        assert body["user"]["doctor_profile"] is None
        assert "password" not in response.text
        assert "password_hash" not in response.text

    def test_doctor_registration_starts_unverified(self, client, doctor_payload):
        body = register(client, doctor_payload).json()

        assert body["user"]["role"] == "doctor"
        assert body["user"]["doctor_profile"]["is_verified"] is False

    def test_doctor_cannot_self_verify(self, client, doctor_payload):
        body = register(client, {**doctor_payload, "is_verified": True}).json()

        assert body["user"]["doctor_profile"]["is_verified"] is False

    def test_email_is_case_insensitive_and_unique(self, client, patient_payload):
        register(client, patient_payload)
        duplicate = register(client, {**patient_payload, "email": "AISHA@example.com"})

        assert duplicate.status_code == 409

    def test_duplicate_license_is_rejected(self, client, doctor_payload):
        register(client, doctor_payload)
        second = register(
            client, {**doctor_payload, "email": "other@example.com"}
        )

        assert second.status_code == 409

    def test_unknown_specialty_is_rejected(self, client, doctor_payload):
        response = register(client, {**doctor_payload, "specialty": "wizardry"})

        assert response.status_code == 422

    def test_weak_password_is_rejected(self, client, patient_payload):
        assert register(client, {**patient_payload, "password": "short"}).status_code == 422
        assert register(client, {**patient_payload, "password": "allletters"}).status_code == 422

    def test_admin_role_cannot_be_requested(self, client, patient_payload):
        response = register(client, {**patient_payload, "role": "admin"})

        assert response.status_code == 422


class TestLogin:
    def test_login_succeeds_with_correct_credentials(self, client, patient_payload):
        register(client, patient_payload)
        response = client.post(
            "/api/v1/auth/login",
            json={"email": patient_payload["email"], "password": patient_payload["password"]},
        )

        assert response.status_code == 200
        assert response.json()["user"]["email"] == patient_payload["email"]

    def test_wrong_password_is_rejected(self, client, patient_payload):
        register(client, patient_payload)
        response = client.post(
            "/api/v1/auth/login",
            json={"email": patient_payload["email"], "password": "wrongpass123"},
        )

        assert response.status_code == 401

    def test_unknown_email_gives_the_same_message_as_a_wrong_password(self, client):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "wrongpass123"},
        )

        assert response.status_code == 401
        assert response.json()["detail"] == "Incorrect email or password."


class TestCurrentUser:
    def test_me_returns_the_authenticated_user(self, client, patient_payload):
        token = token_for(client, patient_payload)
        response = client.get("/api/v1/auth/me", headers=auth(token))

        assert response.status_code == 200
        assert response.json()["email"] == patient_payload["email"]

    def test_me_without_a_token_is_401(self, client):
        assert client.get("/api/v1/auth/me").status_code == 401

    def test_me_with_a_garbage_token_is_401(self, client):
        assert client.get("/api/v1/auth/me", headers=auth("not-a-token")).status_code == 401

    def test_refresh_token_is_not_accepted_as_an_access_token(self, client, patient_payload):
        refresh = register(client, patient_payload).json()["refresh_token"]

        assert client.get("/api/v1/auth/me", headers=auth(refresh)).status_code == 401


class TestRoleGuard:
    def test_doctor_can_reach_a_doctor_route(self, client, doctor_payload):
        token = token_for(client, doctor_payload)

        assert client.get("/api/v1/doctors/me", headers=auth(token)).status_code == 200

    def test_patient_cannot_reach_a_doctor_route(self, client, patient_payload):
        token = token_for(client, patient_payload)
        response = client.get("/api/v1/doctors/me", headers=auth(token))

        assert response.status_code == 403

    def test_anonymous_cannot_reach_a_doctor_route(self, client):
        assert client.get("/api/v1/doctors/me").status_code == 401


class TestRefresh:
    def test_refresh_returns_a_new_pair(self, client, patient_payload):
        refresh = register(client, patient_payload).json()["refresh_token"]
        response = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})

        assert response.status_code == 200
        assert client.get("/api/v1/auth/me", headers=auth(response.json()["access_token"])).status_code == 200

    def test_access_token_is_not_accepted_for_refresh(self, client, patient_payload):
        access = register(client, patient_payload).json()["access_token"]
        response = client.post("/api/v1/auth/refresh", json={"refresh_token": access})

        assert response.status_code == 401

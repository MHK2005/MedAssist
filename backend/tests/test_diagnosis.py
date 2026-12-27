"""Diagnosis engine and API tests.

The load-bearing tests here are the red flag halt and the ownership check.
A conversation that reaches a result is easy; what needs proving is that
an emergency stops the flow before any scoring runs, and that one patient
cannot read another patient's transcript.
"""

import pytest

from seeds.demo_knowledge_base import main as seed_demo


def auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def seeded():
    seed_demo()


@pytest.fixture
def patient_token(client, patient_payload):
    return client.post("/api/v1/auth/register", json=patient_payload).json()["access_token"]


@pytest.fixture
def other_patient_token(client, patient_payload):
    payload = {**patient_payload, "email": "other@example.com"}
    return client.post("/api/v1/auth/register", json=payload).json()["access_token"]


@pytest.fixture
def doctor_token(client, doctor_payload):
    return client.post("/api/v1/auth/register", json=doctor_payload).json()["access_token"]


def start(client, token):
    response = client.post("/api/v1/diagnosis/sessions", headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()


def say(client, token, session_id, text):
    return client.post(
        f"/api/v1/diagnosis/sessions/{session_id}/messages",
        headers=auth(token),
        json={"content": text},
    )


class TestAccessControl:
    def test_doctor_cannot_start_an_assessment(self, client, seeded, doctor_token):
        response = client.post("/api/v1/diagnosis/sessions", headers=auth(doctor_token))
        assert response.status_code == 403

    def test_anonymous_cannot_start_an_assessment(self, client, seeded):
        assert client.post("/api/v1/diagnosis/sessions").status_code == 401

    def test_another_patient_cannot_read_the_session(
        self, client, seeded, patient_token, other_patient_token
    ):
        session_id = start(client, patient_token)["session_id"]

        response = client.get(
            f"/api/v1/diagnosis/sessions/{session_id}", headers=auth(other_patient_token)
        )
        assert response.status_code == 404

    def test_another_patient_cannot_post_into_the_session(
        self, client, seeded, patient_token, other_patient_token
    ):
        session_id = start(client, patient_token)["session_id"]

        assert say(client, other_patient_token, session_id, "fever").status_code == 404


class TestRedFlags:
    def test_chest_pain_halts_on_the_first_turn(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]

        body = say(client, patient_token, session_id, "severe chest pain and I feel sick").json()

        assert body["emergency"] is not None
        assert body["is_complete"] is True
        assert "chest" in " ".join(body["emergency"]["triggered_by"]).lower()

    def test_breathing_difficulty_halts(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]

        body = say(client, patient_token, session_id, "I am struggling to breathe").json()
        assert body["emergency"] is not None

    def test_escalated_session_rejects_further_messages(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]
        say(client, patient_token, session_id, "severe chest pain")

        assert say(client, patient_token, session_id, "also a cough").status_code == 409

    def test_session_is_marked_escalated(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]
        say(client, patient_token, session_id, "severe chest pain")

        body = client.get(
            f"/api/v1/diagnosis/sessions/{session_id}", headers=auth(patient_token)
        ).json()
        assert body["status"] == "escalated"
        assert body["emergency_flagged"] is True


class TestConversation:
    def test_opening_turn_asks_an_open_question(self, client, seeded, patient_token):
        body = start(client, patient_token)
        assert body["input_type"] == "free_text"
        assert body["is_complete"] is False
        assert body["disclaimer"]

    def test_symptoms_are_extracted_from_free_text(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]

        body = say(client, patient_token, session_id, "I have fever, cough and sore throat").json()

        assert set(body["collected"]) >= {"fever", "cough", "sore_throat"}

    def test_negation_is_not_counted_as_present(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]

        body = say(client, patient_token, session_id, "I have a cough but no fever").json()

        assert "cough" in body["collected"]
        assert "fever" not in body["collected"]

    def test_unrecognised_text_asks_again_without_inventing_symptoms(
        self, client, seeded, patient_token
    ):
        session_id = start(client, patient_token)["session_id"]

        body = say(client, patient_token, session_id, "I feel a bit rubbish today").json()

        assert body["collected"] == []
        assert body["is_complete"] is False

    def test_followup_question_offers_yes_no_options(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]

        body = say(client, patient_token, session_id, "fever and body aches").json()

        assert body["is_complete"] is False
        assert body["input_type"] == "yes_no"
        assert [option["value"] for option in body["suggestions"]] == ["yes", "no"]

    def test_yes_answer_records_the_asked_symptom(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]
        say(client, patient_token, session_id, "fever and body aches")

        body = say(client, patient_token, session_id, "yes").json()

        assert len(body["collected"]) >= 3

    def test_the_same_question_is_not_asked_twice(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]
        asked = []
        response = say(client, patient_token, session_id, "fever and cough").json()

        for _ in range(6):
            if response["is_complete"]:
                break
            asked.append(response["assistant_message"])
            response = say(client, patient_token, session_id, "no").json()

        assert len(asked) == len(set(asked))

    def test_conversation_terminates(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]
        response = say(client, patient_token, session_id, "fever and cough").json()

        for _ in range(15):
            if response["is_complete"]:
                break
            response = say(client, patient_token, session_id, "yes").json()

        assert response["is_complete"] is True


class TestAssessment:
    def _run_to_result(self, client, token):
        session_id = start(client, token)["session_id"]
        response = say(client, token, session_id, "I have a runny nose and sneezing").json()
        for _ in range(12):
            if response["is_complete"]:
                break
            response = say(client, token, session_id, "yes").json()
        return session_id

    def test_result_is_ranked_and_traceable(self, client, seeded, patient_token):
        session_id = self._run_to_result(client, patient_token)

        body = client.get(
            f"/api/v1/diagnosis/sessions/{session_id}/result", headers=auth(patient_token)
        ).json()

        assert 1 <= len(body["conditions"]) <= 3
        scores = [c["score"] for c in body["conditions"]]
        assert scores == sorted(scores, reverse=True)
        assert body["engine_type"] == "rule"
        assert body["model_version"] == "rule-1.0"

    def test_result_is_labelled_as_the_demo_knowledge_base(self, client, seeded, patient_token):
        session_id = self._run_to_result(client, patient_token)

        body = client.get(
            f"/api/v1/diagnosis/sessions/{session_id}/result", headers=auth(patient_token)
        ).json()

        assert body["knowledge_base"] == "demo"

    def test_every_rationale_is_non_empty(self, client, seeded, patient_token):
        session_id = self._run_to_result(client, patient_token)

        body = client.get(
            f"/api/v1/diagnosis/sessions/{session_id}/result", headers=auth(patient_token)
        ).json()

        assert all(condition["rationale"].strip() for condition in body["conditions"])

    def test_disclaimer_is_in_the_response_body(self, client, seeded, patient_token):
        session_id = self._run_to_result(client, patient_token)

        body = client.get(
            f"/api/v1/diagnosis/sessions/{session_id}/result", headers=auth(patient_token)
        ).json()

        assert "not a medical diagnosis" in body["disclaimer"].lower()
        assert body["disclaimer_version"] == "v1"

    def test_result_before_completion_is_409(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]

        response = client.get(
            f"/api/v1/diagnosis/sessions/{session_id}/result", headers=auth(patient_token)
        )
        assert response.status_code == 409

    def test_complete_early_produces_a_result(self, client, seeded, patient_token):
        session_id = start(client, patient_token)["session_id"]
        say(client, patient_token, session_id, "sneezing and itchy eyes")

        response = client.post(
            f"/api/v1/diagnosis/sessions/{session_id}/complete", headers=auth(patient_token)
        )
        assert response.status_code == 200
        assert response.json()["conditions"]


class TestHistory:
    def test_history_lists_only_own_sessions(
        self, client, seeded, patient_token, other_patient_token
    ):
        start(client, patient_token)
        start(client, patient_token)
        start(client, other_patient_token)

        mine = client.get("/api/v1/diagnosis/sessions", headers=auth(patient_token)).json()
        theirs = client.get("/api/v1/diagnosis/sessions", headers=auth(other_patient_token)).json()

        assert len(mine) == 2
        assert len(theirs) == 1


class TestWithoutSeedData:
    def test_starting_without_a_knowledge_base_is_503(self, client, patient_token):
        response = client.post("/api/v1/diagnosis/sessions", headers=auth(patient_token))

        assert response.status_code == 503
        assert "seed" in response.json()["detail"].lower()

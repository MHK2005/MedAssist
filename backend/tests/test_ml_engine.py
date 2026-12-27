"""ML engine wiring, using a tiny model trained inside the test.

The model is fitted on synthetic rows generated from the DEMO knowledge
base's hand-written weights. It checks that the engine is selected, that
red flags still halt before scoring, that results are stamped with the
model version, and that it falls back safely. It says nothing medical.
"""

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression

from app.core.model_artifact import ModelArtifact


def auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def seeded():
    from seeds.demo_knowledge_base import main as seed

    seed()


@pytest.fixture
def demo_artifact(seeded, db_session):
    from app.diagnosis.knowledge import load_knowledge_base

    kb = load_knowledge_base(db_session)
    rng = np.random.default_rng(0)
    conditions = sorted(kb.conditions)
    tokens = sorted({c for cond in kb.conditions.values() for c in cond.weights})
    index = {t: i for i, t in enumerate(tokens)}

    rows, labels = [], []
    for code in conditions:
        for _ in range(60):
            row = np.zeros(len(tokens))
            for symptom, (weight, _) in kb.conditions[code].weights.items():
                if rng.random() < weight:
                    row[index[symptom]] = 1
            rows.append(row)
            labels.append(code)
    x, y = np.array(rows), np.array(labels)
    model = LogisticRegression(max_iter=500).fit(x, y)
    classes = list(model.classes_)

    likelihood = np.array([
        [(x[y == c][:, i].sum() + 1) / ((y == c).sum() + 2) for c in classes]
        for i in range(len(tokens))
    ])
    return ModelArtifact(
        model=model,
        version="test-model-1",
        feature_tokens=tokens,
        conditions=classes,
        likelihood=likelihood,
        question_tokens={t: [t] for t in tokens},
        initial_top=["fever", "cough", "headache"],
        trained_on="synthetic-test",
    )


@pytest.fixture
def use_ml(monkeypatch, demo_artifact):
    import app.diagnosis.engine as engine_module
    from app.core.config import get_settings

    settings = get_settings().model_copy(update={"DIAGNOSIS_ENGINE": "ml"})
    monkeypatch.setattr(engine_module, "get_settings", lambda: settings)
    monkeypatch.setattr(engine_module, "load_artifact", lambda: demo_artifact)
    return demo_artifact


@pytest.fixture
def token(client, patient_payload):
    return client.post("/api/v1/auth/register", json=patient_payload).json()["access_token"]


def start(client, token):
    return client.post("/api/v1/diagnosis/sessions", headers=auth(token)).json()


def say(client, token, sid, text):
    return client.post(
        f"/api/v1/diagnosis/sessions/{sid}/messages", headers=auth(token), json={"content": text}
    ).json()


def test_opening_offers_complaint_buttons(client, use_ml, token):
    body = start(client, token)

    labels = [s["label"] for s in body["suggestions"]]
    assert "Fever" in labels


def test_tapping_a_complaint_records_it(client, use_ml, token):
    sid = start(client, token)["session_id"]

    body = say(client, token, sid, "Fever")

    assert "fever" in body["collected"]


def test_red_flag_still_halts_before_the_model(client, use_ml, token):
    sid = start(client, token)["session_id"]

    body = say(client, token, sid, "severe chest pain")

    assert body["emergency"] is not None
    assert body["is_complete"] is True


def test_result_is_stamped_with_the_model_version(client, use_ml, token):
    sid = start(client, token)["session_id"]
    body = say(client, token, sid, "Fever")
    for _ in range(20):
        if body["is_complete"]:
            break
        body = say(client, token, sid, "yes")

    result = client.get(f"/api/v1/diagnosis/sessions/{sid}/result", headers=auth(token)).json()

    assert result["engine_type"] == "ml"
    assert result["model_version"] == "test-model-1"
    probabilities = [c["score"] for c in result["conditions"]]
    assert probabilities == sorted(probabilities, reverse=True)
    assert all(0 <= p <= 1 for p in probabilities)


def test_falls_back_to_rules_when_the_model_does_not_match_the_knowledge_base(
    client, monkeypatch, demo_artifact, token, seeded
):
    import app.diagnosis.engine as engine_module
    from app.core.config import get_settings

    demo_artifact.conditions = ["a_condition_not_in_the_database"] + demo_artifact.conditions[1:]
    settings = get_settings().model_copy(update={"DIAGNOSIS_ENGINE": "ml"})
    monkeypatch.setattr(engine_module, "get_settings", lambda: settings)
    monkeypatch.setattr(engine_module, "load_artifact", lambda: demo_artifact)

    sid = start(client, token)["session_id"]
    body = client.get(f"/api/v1/diagnosis/sessions/{sid}", headers=auth(token)).json()

    assert body["status"] == "active"
    # Rule engine opening, not the ML one: no complaint buttons.
    assert start(client, token)["suggestions"] == []


def test_llm_output_is_validated(monkeypatch, seeded, db_session):
    import app.diagnosis.llm_extract as llm
    from app.core.config import get_settings
    from app.diagnosis.knowledge import load_knowledge_base

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            text = '{"present": ["fever", "made_up_code"], "absent": ["cough"]}'
            return {"candidates": [{"content": {"parts": [{"text": text}]}}]}

    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: FakeResponse())
    settings = get_settings().model_copy(
        update={"LLM_EXTRACTION_ENABLED": True, "GEMINI_API_KEY": "test-key"}
    )

    present, absent = llm.make_gemini_extractor(settings)("fever, no cough", load_knowledge_base(db_session))

    assert present == {"fever": True}
    assert absent == ["cough"]


def test_llm_failure_returns_none(monkeypatch, seeded, db_session):
    import app.diagnosis.llm_extract as llm
    from app.core.config import get_settings
    from app.diagnosis.knowledge import load_knowledge_base

    def boom(*a, **k):
        raise llm.httpx.ConnectError("offline")

    monkeypatch.setattr(llm.httpx, "post", boom)
    settings = get_settings().model_copy(
        update={"LLM_EXTRACTION_ENABLED": True, "GEMINI_API_KEY": "test-key"}
    )

    assert llm.make_gemini_extractor(settings)("fever", load_knowledge_base(db_session)) is None


def test_llm_is_off_by_default():
    from app.core.config import get_settings
    from app.diagnosis.llm_extract import make_gemini_extractor

    assert make_gemini_extractor(get_settings()) is None

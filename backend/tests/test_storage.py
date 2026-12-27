"""Files stored in the database: encrypted at rest, deleted with their record, owner-only."""

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.models.stored_file import StoredFile

PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452") + b"x" * 40


@pytest.fixture
def db_storage(monkeypatch):
    monkeypatch.setenv("STORAGE_BACKEND", "database")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def auth(t):
    return {"Authorization": f"Bearer {t}"}


def test_record_round_trip_in_database(client, db_session, patient_payload, db_storage):
    token = client.post("/api/v1/auth/register", json=patient_payload).json()["access_token"]
    r = client.post("/api/v1/records", headers=auth(token),
                    data={"title": "Blood test", "record_type": "lab_report"},
                    files={"file": ("scan.png", PNG, "image/png")})
    assert r.status_code == 201, r.text
    rid = r.json()["id"]

    rows = db_session.scalars(select(StoredFile)).all()
    assert len(rows) == 1
    assert PNG not in bytes(rows[0].data)  # encrypted at rest

    got = client.get(f"/api/v1/records/{rid}/download", headers=auth(token))
    assert got.status_code == 200 and got.content == PNG
    assert got.headers["content-type"] == "image/png"

    assert client.delete(f"/api/v1/records/{rid}", headers=auth(token)).status_code == 204
    assert db_session.scalars(select(StoredFile)).all() == []

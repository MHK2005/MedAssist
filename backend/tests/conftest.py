"""Test fixtures.

Tests run against a temporary SQLite file rather than Postgres so that
`pytest` works without Docker running. Nothing in Phase 1 uses a
Postgres-specific type. If that changes, point DATABASE_URL at a scratch
Postgres database instead.
"""

import os
import tempfile
from collections.abc import Generator

import pytest

_tmp_db = os.path.join(tempfile.gettempdir(), "medassist_test.sqlite3")

os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp_db}")
os.environ.setdefault("JWT_SECRET_KEY", "test-access-key-long-enough-for-the-validator-0123456789")
os.environ.setdefault("JWT_REFRESH_SECRET_KEY", "test-refresh-key-long-enough-for-the-validator-012345")
os.environ.setdefault("DATA_ENCRYPTION_KEY", "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("DEBUG", "false")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
# Uploads from tests go to a throwaway folder, never into the project.
os.environ.setdefault("UPLOAD_DIR", tempfile.mkdtemp(prefix="medassist_uploads_"))


@pytest.fixture(autouse=True)
def fresh_database() -> Generator[None, None, None]:
    """Drop and recreate every table before each test."""
    from app.db.base import Base
    from app.db.session import engine
    import app.models  # noqa: F401  registers the models on Base.metadata

    if os.environ.get("TEST_USE_MIGRATED_SCHEMA") == "1":
        # PostgreSQL already built by `alembic upgrade head`: test the real migrations,
        # and just empty the tables between tests.
        from sqlalchemy import text

        def wipe() -> None:
            names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
            with engine.begin() as conn:
                conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))

        wipe()
        yield
        wipe()
        return
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session() -> Generator:
    """Direct database access, for setting up state the API will not let you
    create. Verifying a doctor is the main case: registration deliberately
    has no path to it."""
    from app.db.session import SessionLocal

    with SessionLocal() as session:
        yield session


@pytest.fixture
def client() -> Generator:
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def patient_payload() -> dict:
    return {
        "role": "patient",
        "email": "aisha@example.com",
        "password": "testpass123",
        "full_name": "Aisha Khan",
        "city": "Karachi",
    }


@pytest.fixture
def doctor_payload() -> dict:
    return {
        "role": "doctor",
        "email": "dr.rehman@example.com",
        "password": "Testpass123",
        "full_name": "Dr Sana Rehman",
        "specialty": "cardiology",
        "license_number": "PMDC-12345",
        "phone": "03001234567",
        "cnic": "42101-1234567-1",
        "degree": "MBBS",
        "university": "Dow University of Health Sciences",
        "graduation_year": 2010,
        "experience_years": 9,
        "consultation_fee": "2500.00",
        "city": "Karachi",
        "postgraduate_qualifications": "FCPS Cardiology",
        "consultation_type": "both",
        "hospital_name": "Aga Khan Hospital",
        "clinic_address": "Stadium Road",
        "availability": [
            {"weekday": 0, "start_time": "09:00:00", "end_time": "13:00:00",
             "slot_minutes": 30, "consult_type": "both"},
        ],
        "accept_terms": True,
        "accept_privacy": True,
        "declare_accurate": True,
        "authorize_verification": True,
    }

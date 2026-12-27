"""A production server must refuse to start with development settings."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

BASE = dict(
    JWT_SECRET_KEY="a" * 40, JWT_REFRESH_SECRET_KEY="b" * 40,
    DATA_ENCRYPTION_KEY="MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=",
    ENVIRONMENT="production", DEBUG=False, RATE_LIMIT_ENABLED=True, STORAGE_BACKEND="database",
    CORS_ORIGINS="https://medassist.example.com",
    DATABASE_URL="postgresql://u:p@db.example.com/medassist",
)


def make(**over):
    return Settings(_env_file=None, **{**BASE, **over})


def test_good_production_settings_load_and_url_gets_a_driver():
    s = make()
    assert s.DATABASE_URL.startswith("postgresql+psycopg2://")
    assert make(DATABASE_URL="postgres://u:p@h/db").DATABASE_URL.startswith("postgresql+psycopg2://")


@pytest.mark.parametrize("over", [
    {"DATABASE_URL": "sqlite:///x.db"},
    {"DEBUG": True},
    {"RATE_LIMIT_ENABLED": False},
    {"CORS_ORIGINS": "http://localhost:5173"},
    {"CORS_ORIGINS": "http://medassist.example.com"},
    {"STORAGE_BACKEND": "disk"},
])
def test_unsafe_production_settings_are_refused(over):
    with pytest.raises(ValidationError):
        make(**over)


def test_development_is_unaffected():
    make(ENVIRONMENT="development", DATABASE_URL="sqlite:///x.db", DEBUG=True,
         CORS_ORIGINS="http://localhost:5173", STORAGE_BACKEND="disk")

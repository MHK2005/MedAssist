"""Application settings.

Every value is read from the environment. Nothing has a secret default:
if JWT_SECRET_KEY is missing the application refuses to start, which is
what we want. See .env.example at the repository root for the full list.
"""

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "MedAssist API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "test", "production"] = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = Field(
        ...,
        description="postgresql+psycopg2://user:password@host:5432/dbname",
    )

    # Authentication. Not used until Phase 1, but declared here so a
    # missing secret fails at startup rather than at first login.
    JWT_SECRET_KEY: str
    JWT_REFRESH_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Encrypts CNIC numbers and identity documents at rest. A Fernet key:
    #   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # Back it up. Without it, stored CNICs and documents cannot be read.
    DATA_ENCRYPTION_KEY: str

    # CORS. Comma separated list in the environment.
    CORS_ORIGINS: str = "http://localhost:5173"

    # Diagnosis engine selection. "rule" is the guaranteed fallback and
    # the only engine that will exist before Phase 2 is complete.
    # rule: guaranteed fallback. ml: trained classifier plus information
    # gain, needs a model artifact and the DDXPlus knowledge base.
    DIAGNOSIS_ENGINE: Literal["rule", "ml"] = "rule"

    # Optional LLM symptom extraction, layered on whichever engine is active.
    # Off unless a key is set AND this is true.
    LLM_EXTRACTION_ENABLED: bool = False
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    LLM_TIMEOUT_SECONDS: float = 8.0

    # Conversational assistant. Any OpenAI-compatible chat API works: Groq,
    # OpenAI, Google Gemini, OpenRouter, or a local Ollama. The default is Groq.
    # Without LLM_API_KEY the assistant is off and the guided assessment is used.
    # "Medassist" is the name the key was saved under on the live server, where
    # a secret cannot be renamed. Matching ignores case.
    LLM_API_KEY: str = Field("", validation_alias=AliasChoices("LLM_API_KEY", "MEDASSIST"))
    LLM_BASE_URL: str = "https://api.groq.com/openai/v1"
    LLM_MODEL: str = "openai/gpt-oss-120b"
    # Tried when the main model is rate limited or failing. Empty to disable.
    LLM_FALLBACK_MODEL: str = "openai/gpt-oss-20b"
    ASSISTANT_TIMEOUT_SECONDS: float = 30.0

    # Doctor availability is entered in local clinic time. Stored as UTC.
    CLINIC_TIMEZONE: str = "Asia/Karachi"

    # Medical record uploads. Kept outside the web root and gitignored.
    UPLOAD_DIR: str = "uploads"
    # disk: files under UPLOAD_DIR (development, or a server with a persistent disk).
    # database: encrypted bytes in PostgreSQL, so hosts with throw-away disks lose nothing.
    STORAGE_BACKEND: Literal["disk", "database"] = "disk"
    MAX_UPLOAD_MB: int = 5

    # Where links in emails point.
    FRONTEND_URL: str = "http://localhost:5173"

    # Outgoing email. With no SMTP_HOST nothing is sent: in development the
    # link is returned to the caller and logged so the flow can be tried.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "MedAssist <no-reply@medassist.local>"
    SMTP_STARTTLS: bool = True

    # Phone OTP. "none" disables it; the UI then says phone verification is
    # not available. "twilio" needs the three TWILIO_ values.
    SMS_PROVIDER: Literal["none", "twilio"] = "none"
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""

    # Per-IP request limits on sign-in, registration and code endpoints.
    RATE_LIMIT_ENABLED: bool = True

    # Video, Phase 6.
    JITSI_BASE_URL: str = "https://meet.jit.si"
    VIDEO_JOIN_MINUTES_BEFORE: int = 15
    VIDEO_JOIN_MINUTES_AFTER: int = 60

    @field_validator("DATABASE_URL")
    @classmethod
    def _driver_prefix(cls, value: str) -> str:
        """Hosts hand out postgres:// or postgresql:// URLs. SQLAlchemy needs a driver name."""
        for plain in ("postgres://", "postgresql://"):
            if value.startswith(plain):
                return "postgresql+psycopg2://" + value[len(plain):]
        return value

    @model_validator(mode="after")
    def _production_rules(self) -> "Settings":
        """A production server refuses to start with development settings."""
        if self.ENVIRONMENT != "production":
            return self
        problems = []
        if self.DATABASE_URL.startswith("sqlite"):
            problems.append("DATABASE_URL must be PostgreSQL, not SQLite")
        if self.DEBUG:
            problems.append("DEBUG must be false")
        if not self.RATE_LIMIT_ENABLED:
            problems.append("RATE_LIMIT_ENABLED must be true")
        for origin in self.cors_origin_list:
            if "localhost" in origin or "127.0.0.1" in origin or not origin.startswith("https://"):
                problems.append(f"CORS_ORIGINS must be https and public, got {origin}")
        if self.STORAGE_BACKEND == "disk":
            problems.append("STORAGE_BACKEND must be 'database' unless the host has a persistent disk "
                            "(set STORAGE_BACKEND=database)")
        if problems:
            raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self

    @field_validator("JWT_SECRET_KEY", "JWT_REFRESH_SECRET_KEY")
    @classmethod
    def _reject_placeholder_secrets(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError(
                "JWT secrets must be at least 32 characters. "
                "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
        return value

    @field_validator("DATA_ENCRYPTION_KEY")
    @classmethod
    def _valid_fernet_key(cls, value: str) -> str:
        from cryptography.fernet import Fernet

        try:
            Fernet(value.encode())
        except Exception as exc:  # noqa: BLE001
            raise ValueError(
                "DATA_ENCRYPTION_KEY must be a Fernet key. Generate one with: "
                "python -c \"from cryptography.fernet import Fernet; "
                "print(Fernet.generate_key().decode())\""
            ) from exc
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Cached so the environment is parsed once per process."""
    return Settings()  # type: ignore[call-arg]

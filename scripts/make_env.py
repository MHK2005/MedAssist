"""Create backend/.env for local development if it does not exist.

Uses SQLite so no database server is needed, and generates fresh JWT
secrets. Never overwrites an existing .env.

    python scripts/make_env.py
"""

import secrets
from pathlib import Path

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parents[1]
target = ROOT / "backend" / ".env"

if target.exists():
    print(f"{target} already exists, leaving it alone.")
    if "DATA_ENCRYPTION_KEY" not in target.read_text(encoding="utf-8"):
        with target.open("a", encoding="utf-8") as handle:
            handle.write(f"\nDATA_ENCRYPTION_KEY={Fernet.generate_key().decode()}\n")
        print("Added DATA_ENCRYPTION_KEY. Back up backend/.env: without this key, stored")
        print("CNIC numbers and identity documents cannot be read.")
else:
    target.write_text(
        "\n".join([
            "ENVIRONMENT=development",
            "DEBUG=true",
            "# SQLite for local development. For PostgreSQL use:",
            "# DATABASE_URL=postgresql+psycopg2://medassist:medassist@localhost:5432/medassist",
            "DATABASE_URL=sqlite:///./medassist.db",
            f"JWT_SECRET_KEY={secrets.token_urlsafe(48)}",
            f"JWT_REFRESH_SECRET_KEY={secrets.token_urlsafe(48)}",
            f"DATA_ENCRYPTION_KEY={Fernet.generate_key().decode()}",
            "CORS_ORIGINS=http://localhost:5173",
            "CLINIC_TIMEZONE=Asia/Karachi",
            "DIAGNOSIS_ENGINE=rule",
            "LLM_EXTRACTION_ENABLED=false",
            "GEMINI_API_KEY=",
            "JITSI_BASE_URL=https://meet.jit.si",
            "",
        ]),
        encoding="utf-8",
    )
    print(f"Created {target} with fresh secrets and a SQLite database.")
    print("Back up backend/.env: without DATA_ENCRYPTION_KEY, stored CNICs and documents are unreadable.")

frontend_env = ROOT / "frontend" / ".env"
if not frontend_env.exists():
    frontend_env.write_text("VITE_API_BASE_URL=http://localhost:8000/api/v1\n", encoding="utf-8")
    print(f"Created {frontend_env}")

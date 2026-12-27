"""Create the admin account.

Admins cannot register through the API. Run this once after migrating:

    cd backend
    python -m seeds.create_admin

The password is read from the ADMIN_PASSWORD environment variable so it
never appears in this file or in your shell history when using a .env.
"""

import getpass
import os
import sys

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User, UserRole
from app.services.auth_service import get_user_by_email, normalise_email


def main() -> int:
    email = os.getenv("ADMIN_EMAIL")
    password = os.getenv("ADMIN_PASSWORD")

    # Run by hand, ask instead of failing, so setup scripts can use it.
    if sys.stdin.isatty():
        if not email:
            email = input("Admin email: ").strip()
        if not password:
            password = getpass.getpass("Admin password (min 8 characters, hidden): ")
            if password != getpass.getpass("Repeat password: "):
                print("The passwords do not match.", file=sys.stderr)
                return 1
    email = email or "admin@example.com"

    if not password:
        print("Set ADMIN_PASSWORD before running this script.", file=sys.stderr)
        return 1
    if len(password) < 8:
        print("ADMIN_PASSWORD must be at least 8 characters.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        if get_user_by_email(db, email) is not None:
            print(f"An account already exists for {email}. Nothing to do.")
            return 0

        db.add(
            User(
                email=normalise_email(email),
                password_hash=hash_password(password),
                role=UserRole.ADMIN,
                full_name="Platform administrator",
            )
        )
        db.commit()

    print(f"Created admin account for {email}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

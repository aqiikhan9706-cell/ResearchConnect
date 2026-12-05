"""CLI helper to create an initial administrator account from environment variables.

Admin accounts are NEVER publicly registerable via the REST API.
Usage:
    python -m app.core.seed_admin
"""

import sys

from app.config import settings
from app.core.security import hash_password
from app.database import SessionLocal
from app.models.notification import EmailPreference
from app.models.user import User


def seed_admin() -> int:
    email = (settings.ADMIN_EMAIL or "").strip().lower()
    password = (settings.ADMIN_PASSWORD or "").strip()
    full_name = (settings.ADMIN_FULL_NAME or "System Administrator").strip()

    if not email or not password:
        print("ADMIN_EMAIL and ADMIN_PASSWORD must be set in backend/.env.")
        return 1
    if len(password) < 8:
        print("ADMIN_PASSWORD must be at least 8 characters.")
        return 1
    if SessionLocal is None:
        print("DATABASE_URL is not configured in backend/.env.")
        return 1

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            if existing.role != "admin":
                print(f"User {email} already exists with role '{existing.role}'. Aborting.")
                return 1
            print(f"Admin account {email} already exists.")
            return 0

        admin = User(
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.flush()
        db.add(EmailPreference(user_id=admin.id, email_opt_in=False))
        db.commit()
        print(f"Created admin account: {email}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(seed_admin())

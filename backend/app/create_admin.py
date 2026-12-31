"""Create the admin account, or reset its password. Nothing is stored in plain text.

    python -m app.create_admin
"""
from getpass import getpass

from sqlalchemy import select

from .db import new_session
from .models import User
from .security import hash_password


def main() -> None:
    email = input("Admin email: ").strip().lower()
    password = getpass("New password (min 8 characters): ")
    if "@" not in email or len(password) < 8 or password != getpass("Repeat password: "):
        raise SystemExit("Not saved: check the email, the length, and that both passwords match.")
    with new_session() as db:
        user = db.scalar(select(User).limit(1)) or User()  # single administrator
        user.email, user.password_hash = email, hash_password(password)
        db.add(user)
        db.commit()
    print("Admin account saved.")


if __name__ == "__main__":
    main()

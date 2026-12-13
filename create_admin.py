
from getpass import getpass
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from mongo_db import users, test_connection
from auth import hash_password


def create_admin():
    if not test_connection():
        return

    print("\n--- RetinaScope AI Admin Setup ---")

    email = input("Admin email: ").strip().lower()
    password = getpass("Admin password: ")
    confirm = getpass("Confirm password: ")

    if not email or "@" not in email:
        print("Enter a valid email address.")
        return

    if len(password) < 12:
        print("Password must contain at least 12 characters.")
        return

    if password != confirm:
        print("Passwords do not match.")
        return

    admin = {
        "name": "Administrator",
        "email": email,
        "password_hash": hash_password(password),
        "role": "admin",
        "is_active": True,
        "created_at": datetime.now(timezone.utc)
    }

    try:
        users.insert_one(admin)
        print("\nAdmin account created successfully!")

    except DuplicateKeyError:
        print("\nAn account with this email already exists.")


if __name__ == "__main__":
    create_admin()

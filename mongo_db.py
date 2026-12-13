
import os
from datetime import datetime, timezone

from pymongo import MongoClient, DESCENDING
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")
DATABASE_NAME = os.getenv("MONGODB_DATABASE", "retinascope")

if not MONGODB_URI:
    raise ValueError("MONGODB_URI is missing from .env")

client = MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=5000
)

db = client[DATABASE_NAME]

# MongoDB collections
users = db["users"]
records = db["records"]
activity_logs = db["activity_logs"]


def test_connection():
    try:
        client.admin.command("ping")
        print("MongoDB connected successfully!")
        print("Database:", DATABASE_NAME)
        return True

    except Exception as error:
        print("Connection failed:", error)
        return False


def initialize_database():
    # User account indexes
    users.create_index("email", unique=True)

    # Scan record indexes
    records.create_index("user_id")
    records.create_index("created_at")
    records.create_index([
        ("user_id", 1),
        ("created_at", DESCENDING)
    ])

    # Activity log indexes
    activity_logs.create_index("user_id")
    activity_logs.create_index("created_at")
    activity_logs.create_index([
        ("user_id", 1),
        ("created_at", DESCENDING)
    ])

    print("MongoDB collections and indexes initialized!")


def log_activity(user_id, action, details=None):
    """Save a user or administrator activity."""

    activity_logs.insert_one({
        "user_id": user_id,
        "action": action,
        "details": details or {},
        "created_at": datetime.now(timezone.utc)
    })


if __name__ == "__main__":

    if test_connection():
        initialize_database()

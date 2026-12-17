"""One MongoDB database shared by records, tickets and Curo."""
from datetime import date, datetime, timezone

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument

from app import config

client = MongoClient(config.MONGODB_URI, serverSelectionTimeoutMS=4000, tz_aware=True)
db = client[config.MONGODB_DB]


def now() -> datetime:
    # MongoDB stores milliseconds, so trim to match what is read back
    n = datetime.now(timezone.utc)
    return n.replace(microsecond=n.microsecond // 1000 * 1000)


def next_id(prefix: str) -> str:
    """Readable, collision-free ids such as CURA-1001 (atomic counter)."""
    row = db.counters.find_one_and_update(
        {"_id": prefix}, {"$inc": {"n": 1}}, upsert=True, return_document=ReturnDocument.AFTER
    )
    return f"{prefix}-{1000 + row['n']}"


def ensure_indexes() -> None:
    db.users.create_index("email", unique=True)
    # Children without a login have user_id None, so only real logins must be unique
    db.patients.create_index("user_id", unique=True, partialFilterExpression={"user_id": {"$type": "objectId"}})
    db.guardianships.create_index([("guardian_id", ASCENDING), ("patient_id", ASCENDING)], unique=True)
    db.guardianships.create_index("patient_id")
    db.families.create_index("owner_id", unique=True)
    db.family_members.create_index([("family_id", ASCENDING), ("patient_id", ASCENDING)], unique=True)
    db.visits.create_index([("patient_id", ASCENDING), ("date", DESCENDING)])
    db.visits.create_index([("doctor_id", ASCENDING), ("patient_id", ASCENDING)])
    db.tickets.create_index([("queue", ASCENDING), ("status", ASCENDING), ("updated_at", DESCENDING)])
    db.tickets.create_index("patient_id")
    db.auditlogs.create_index([("at", DESCENDING)])
    db.auditlogs.create_index("patient_id")
    db.chatsessions.create_index("user_id", unique=True)
    db.consents.create_index([("patient_id", ASCENDING), ("doctor_id", ASCENDING), ("status", ASCENDING)])
    db.codes.create_index([("patient_id", ASCENDING), ("purpose", ASCENDING)], unique=True)
    db.codes.create_index("expires_at", expireAfterSeconds=0)
    db.faqs.create_index(
        [("question", "text"), ("keywords", "text"), ("answer", "text")],
        weights={"question": 10, "keywords": 8, "answer": 2},
        name="faq_text",
    )


def out(value):
    """Make a Mongo document JSON-safe and rename _id to id."""
    if isinstance(value, dict):
        return {("id" if k == "_id" else k): out(v) for k, v in value.items()}
    if isinstance(value, list):
        return [out(v) for v in value]
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value

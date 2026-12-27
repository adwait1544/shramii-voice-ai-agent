import os
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME = "repair_service_logs"


def get_mongo_db():
    """Return the MongoDB database instance."""
    client = MongoClient(MONGO_URI)
    return client[DB_NAME]


def save_transcript(customer_id: int, phone: str, transcript: str, dtmf_key: str = None):
    """Save a raw call transcript document."""
    db = get_mongo_db()
    doc = {
        "customer_id": customer_id,
        "phone": phone,
        "dtmf_key": dtmf_key,
        "transcript": transcript,
        "created_at": datetime.now(timezone.utc),
    }
    result = db.call_transcripts.insert_one(doc)
    return str(result.inserted_id)


def save_extracted_json(customer_id: int, extracted_data: dict, raw_text: str):
    """Save structured JSON extracted by the Detail Agent."""
    db = get_mongo_db()
    doc = {
        "customer_id": customer_id,
        "raw_text": raw_text,
        "extracted_data": extracted_data,
        "created_at": datetime.now(timezone.utc),
    }
    result = db.extracted_json.insert_one(doc)
    return str(result.inserted_id)


def save_decision_log(customer_id: int, route: str, decision: str, reason: str, extra: dict = None):
    """Save the Decision Agent's reasoning and routing log."""
    db = get_mongo_db()
    doc = {
        "customer_id": customer_id,
        "route": route,          # e.g., "scheduled", "human_handoff", "cancelled", "do_not_call"
        "decision": decision,
        "reason": reason,
        "extra": extra or {},
        "created_at": datetime.now(timezone.utc),
    }
    result = db.agent_decision_logs.insert_one(doc)
    return str(result.inserted_id)


def get_human_handoff_cases():
    """Demo query: find all cases sent to a human."""
    db = get_mongo_db()
    return list(db.agent_decision_logs.find({"route": "human_handoff"}, {"_id": 0}))

def clear_test_collections():
    """Clear demo collections before a test run so repeated runs stay idempotent."""
    db = get_mongo_db()
    db.call_transcripts.delete_many({})
    db.extracted_json.delete_many({})
    db.agent_decision_logs.delete_many({})
    
if __name__ == "__main__":
    db = get_mongo_db()
    print("✅ Connected to MongoDB:", db.name)
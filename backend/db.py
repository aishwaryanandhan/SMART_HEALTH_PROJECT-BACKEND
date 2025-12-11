from motor.motor_asyncio import AsyncIOMotorClient
from bson.objectid import ObjectId

MONGO_URL = "mongodb://localhost:27017"
MONGO_DB = "smart_health_db"

client = AsyncIOMotorClient(MONGO_URL)
db = client[MONGO_DB]

user_collection = db["users"]
patient_files_collection = db["patients_files"]

def get_db():
    return db

def oid_to_str(doc: dict) -> dict:
    if not doc:
        return doc

    d = doc.copy()
    if "_id" in d:
        d["id"] = str(d["_id"])
        del d["_id"]
    return d

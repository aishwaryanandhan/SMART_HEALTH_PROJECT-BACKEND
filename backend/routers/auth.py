from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from passlib.context import CryptContext
from jose import jwt, JWTError
from datetime import datetime, timedelta
from typing import Optional,Dict, List
from bson import ObjectId
from backend.db import db, user_collection, oid_to_str
from datetime import date
from passlib.context import CryptContext
from jose import jwt,JWTError
from fastapi import Header, Depends, Form
from fastapi import UploadFile, File
import os


pwd_context=CryptContext(schemes=["bcrypt_sha256"],deprecated="auto")
SECRET_KEY = "dev_secret_change_me"
ALGORITHM = "HS256"

router = APIRouter()

class Register(BaseModel):
    username: str
    password: str
    role: str  # admin, patient, doctor

class Login(BaseModel):
    username: str
    password: str

class AdminAuth(BaseModel):
    admin_username: str
    admin_password: str

class Doctorcreate(BaseModel):
    username: str
    password:str
    name: str
    phone_number: Optional[str]
    age:Optional[ int]
    location: Optional[str]
    sex:Optional [str]  
    dob: Optional[date]
    blood_group: Optional[str] 

class Patientcreate(BaseModel):
    username: str
    password:str    
    name: Optional[str]=None
    phone_number: Optional[str]=None
    age:Optional[ int]=None
    location: Optional[str]=None
    sex:Optional [str]=None
    dob: Optional[date]=None
    blood_group: Optional[str]=None 
    history: Optional[str]=None

class DoctorCreateWithAdmin(BaseModel):
    doctor: Doctorcreate
    admin: AdminAuth

class PatientCreateWithAdmin(BaseModel):
    patient: Patientcreate
    admin: AdminAuth

class PatientFormModel(BaseModel):
    """Simple patient form model for frontend forms"""
    username: str
    password: str
    name: Optional[str] = None
    phone_number: Optional[str] = None
    age: Optional[int] = None
    location: Optional[str] = None
    sex: Optional[str] = None
    dob: Optional[date] = None
    blood_group: Optional[str] = None
    history: Optional[str] = None
    admin_username: str
    admin_password: str


def get_password_hash(password: str) -> str:
    # truncate to bcrypt max length if necessary (bcrypt handles internally mostly)
    if len(password.encode("utf-8")) > 72:
        password = password.encode("utf-8")[:72].decode("utf-8", errors="ignore")
    return pwd_context.hash(password)

def verify_password_hash(plain: str, hashed: str) -> bool:
    if len(plain.encode("utf-8")) > 72:
        plain = plain.encode("utf-8")[:72].decode("utf-8", errors="ignore")
    return pwd_context.verify(plain, hashed)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(hours=8))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str) ->dict:
    try:
        return jwt.decode(token,SECRET_KEY, algorithm=ALGORITHM)
    except JWTError:
        return {}

def serialize_response(doc: dict) -> dict:
    """Convert datetime.date objects to strings for JSON serialization"""
    if not doc:
        return doc
    
    d = doc.copy()
    
    # Convert ObjectId to string
    if "_id" in d:
        d["id"] = str(d["_id"])
        del d["_id"]
    
    # Convert dates to strings recursively
    def convert_dates(obj):
        if isinstance(obj, dict):
            return {k: convert_dates(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [convert_dates(item) for item in obj]
        elif isinstance(obj, date):
            return obj.isoformat()
        return obj
    
    return convert_dates(d)

def prepare_for_db(data: dict) -> dict:
    """Convert date objects to ISO strings before saving to MongoDB"""
    def convert_dates(obj):
        if isinstance(obj, dict):
            return {k: convert_dates(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [convert_dates(item) for item in obj]
        elif isinstance(obj, date) and not isinstance(obj, datetime):
            return obj.isoformat()
        return obj
    
    return convert_dates(data)



async def get_current_user(authorization: Optional[str] = Header(None, alias="Authorization")) -> dict:

    # 1. Missing header
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Authorization header missing"
        )

    # 2. Must start with Bearer
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Invalid authorization header format"
        )

    # 3. Extract actual token
    token = authorization.split(" ", 1)[1]

    # 4. Decode JWT
    payload = decode_token(token)

    if not isinstance(payload, dict):
        raise HTTPException(status_code=401, detail="Invalid token payload")

    # 5. Extract user ID
    sub = payload.get("sub")
    if not sub:
        raise HTTPException(status_code=401, detail="Invalid token")

    # 6. Fetch user from DB
    try:
        user = await user_collection.find_one({"_id": ObjectId(sub)})
    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid token or malformed user ID"
        )

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    #  Return cleaned user object
    return oid_to_str(user)

@router.post("/register")
async def register(user: Register):
    existing_count = await user_collection.count_documents({})
    print("existing user count:", existing_count)
    print("signup data:", user)

    # First user MUST be admin
    if existing_count == 0:
        if user.role != "admin":
            raise HTTPException(status_code=400, detail="first user must be admin")

        # DEFINE user_doc 
        user_doc = {
            "username": user.username,
            "hashed_password": get_password_hash(user.password),
            "role": "admin"
        }

        res = await user_collection.insert_one(user_doc)
        user_doc["_id"] = res.inserted_id
        return serialize_response(user_doc)

    # If NOT first user → normal registration
    if await user_collection.find_one({"username": user.username}):
        raise HTTPException(status_code=400, detail="username exists")

    user_doc = {
        "username": user.username,
        "hashed_password": get_password_hash(user.password),
        "role": user.role
    }

    res = await user_collection.insert_one(user_doc)
    user_doc["_id"] = res.inserted_id
    return serialize_response(user_doc)


@router.post("/login")
async def login(data: Login):
    user = await user_collection.find_one({"username": data.username})

    if not user or not verify_password_hash(data.password, user.get("hashed_password", "")):
        raise HTTPException(status_code=401, detail="invalid credentials")

    token = create_access_token({
        "sub": str(user["_id"]),
        "role": user["role"]
    })

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": serialize_response(user)
    }
@router.post("/create_doctor")
async def create_doctor(
    data: Doctorcreate,
    admin_username: str,
    admin_password: str
):
    # Verify admin credentials
    admin_user = await user_collection.find_one({"username": admin_username})
    if not admin_user or not verify_password_hash(admin_password, admin_user.get("hashed_password", "")):
        raise HTTPException(status_code=401, detail="invalid admin credentials")
    
    if admin_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="only admin can create doctor accounts")
    
    if await user_collection.find_one({"username": data.username}):
        raise HTTPException(status_code=400, detail="username exists")

    profile_dict = data.dict(exclude={"username", "password"})
    profile_dict = prepare_for_db(profile_dict)
    
    user = {
        "username": data.username,
        "hashed_password": get_password_hash(data.password),
        "role": "doctor",
        "profile": profile_dict
    }

    res = await user_collection.insert_one(user)
    user["_id"] = res.inserted_id
    return serialize_response(user)


@router.post("/create_patient")
async def create_patient(
    username: str = Form(...),
    password: str = Form(...),
    name: Optional[str] = Form(None),
    phone_number: Optional[str] = Form(None),
    age: Optional[str] = Form(None),
    location: Optional[str] = Form(None),
    sex: Optional[str] = Form(None),
    dob: Optional[str] = Form(None),
    blood_group: Optional[str] = Form(None),
    history: Optional[str] = Form(None),
    admin_username: str = Form(...),
    admin_password: str = Form(...),
    files: List[UploadFile] = File(None)
):
    # Convert age to int if provided
    age_int = None
    if age:
        try:
            age_int = int(age)
        except ValueError:
            raise HTTPException(status_code=400, detail="age must be a number")
    
    # Verify admin credentials
    admin_user = await user_collection.find_one({"username": admin_username})
    if not admin_user or not verify_password_hash(admin_password, admin_user.get("hashed_password", "")):
        raise HTTPException(status_code=401, detail="invalid admin credentials")
    
    if admin_user.get("role") not in ["admin", "doctor"]:
        raise HTTPException(status_code=403, detail="only admin or doctor can create patient")

    # Username exists check
    if await user_collection.find_one({"username": username}):
        raise HTTPException(status_code=400, detail="username exists")

    # Prepare profile data
    profile_dict = {
        "name": name,
        "phone_number": phone_number,
        "age": age_int,
        "location": location,
        "sex": sex,
        "dob": dob,
        "blood_group": blood_group,
        "history": history
    }
    
    # Remove None values
    profile_dict = {k: v for k, v in profile_dict.items() if v is not None}
    profile_dict = prepare_for_db(profile_dict)
    
    user = {
        "username": username,
        "hashed_password": get_password_hash(password),
        "role": "patient",
        "profile": profile_dict
    }

    res = await user_collection.insert_one(user)

    # 🟢 FILE UPLOAD — MUST BE INSIDE FUNCTION
    upload_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "uploads"))
    os.makedirs(upload_dir, exist_ok=True)

    saved_files = []

    if files:
        for f in files:
            filename = f.filename
            dest = os.path.join(upload_dir, filename)

            content = await f.read()
            with open(dest, "wb") as fh:
                fh.write(content)

            saved_files.append({"filename": filename, "path": dest})

        # Save the file data in DB
        await user_collection.update_one(
            {"_id": res.inserted_id},
            {"$set": {"files": saved_files}}
        )

    # Return newly created user
    user["_id"] = res.inserted_id
    return serialize_response(user)


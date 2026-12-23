"""
server.py — FastAPI backend for ClinixAI / Doctify
Runs on port 8001 via Emergent supervisor
"""
import sys, os, json, hashlib, uuid
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# Add ai-pipeline to path
AI_PIPELINE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ai-pipeline')
sys.path.insert(0, AI_PIPELINE_PATH)

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text

from .database import engine, SessionLocal, get_db
from . import model as models

from pydantic import BaseModel, Field

from typing import Literal

# Authentication configuration
JWT_SECRET = os.getenv("DOCTIFY_SECRET_KEY")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60

password_hasher = PasswordHash.recommended()
bearer_scheme = HTTPBearer(auto_error=False)

if not JWT_SECRET or len(JWT_SECRET) < 40:
    raise RuntimeError("DOCTIFY_SECRET_KEY is missing or too short in backend/.env")

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )

    try:
        payload = jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM]
        )

        user_id = int(payload.get("sub"))

    except (jwt.InvalidTokenError, TypeError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = db.query(models.User).filter(
        models.User.id == user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User account not found"
        )

    return user


def require_roles(*allowed_roles):
    def role_checker(
        current_user: models.User = Depends(get_current_user)
    ):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to perform this action"
            )

        return current_user

    return role_checker


# ── AI pipeline ──────────────────────────────
try:
    from ai_pipeline_connector import transcribe_audio_real, extract_medical_record_real
    AI_PIPELINE_AVAILABLE = True
    print("[Startup] AI pipeline loaded")
except Exception as e:
    AI_PIPELINE_AVAILABLE = False
    print(f"[Startup] AI pipeline unavailable: {e}")

# ── LLM response cache ────────────────────────
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")

def _cache_get(transcript: str, language: str):
    os.makedirs(CACHE_DIR, exist_ok=True)
    key = hashlib.md5(f"{transcript.strip()}|{language}".encode()).hexdigest()[:12]
    path = os.path.join(CACHE_DIR, f"{key}.json")
    if os.path.exists(path):
        print(f"[Cache] Hit {key}")
        with open(path) as f:
            return json.load(f)
    return None

def _cache_put(transcript: str, language: str, result: dict):
    os.makedirs(CACHE_DIR, exist_ok=True)
    key = hashlib.md5(f"{transcript.strip()}|{language}".encode()).hexdigest()[:12]
    with open(os.path.join(CACHE_DIR, f"{key}.json"), "w") as f:
        json.dump(result, f, indent=2)

# ── App setup ─────────────────────────────────

app = FastAPI(title="ClinixAI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Startup: schema migration + seed users ────

@app.on_event("startup")
def migrate_and_seed():
    models.Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    # Add new columns if they don't exist (SQLite migration)
    with engine.connect() as conn:
        existing = {row[1] for row in conn.execute(text("PRAGMA table_info(patients)"))}
        new_cols = [
            ("urgency_level",       "VARCHAR DEFAULT 'normal'"),
            ("prescription_status", "VARCHAR DEFAULT 'pending'"),
            ("follow_up_date",      "VARCHAR"),
            ("transcript",          "TEXT"),
            ("phone",               "VARCHAR"),
            ("billing_status",      "VARCHAR DEFAULT 'unpaid'"),
            ("total_fee",           "INTEGER DEFAULT 0"),
            ("billing_notes",       "TEXT"),
            ("custom_fields_json",  "TEXT"),
        ]
        for col, definition in new_cols:
            if col not in existing:
                conn.execute(text(f"ALTER TABLE patients ADD COLUMN {col} {definition}"))
        conn.commit()

    # Migrate any remaining plaintext passwords to Argon2.
    # Existing Argon2 hashes are left unchanged.
    for user in db.query(models.User).all():
        if not user.password.startswith("$argon2"):
            user.password = password_hasher.hash(user.password)

    db.commit()
    db.close()

# ── AUTH ──────────────────────────────────────

class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1)
class PatientRegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    age: int = Field(ge=1, le=120)
    language: str = Field(default="hi", min_length=2, max_length=10)
    phone: str | None = Field(default=None, max_length=20)
class ConsultationAnalyzeRequest(BaseModel):
    transcript: str = Field(default="", max_length=50000)
    patient_id: str | None = Field(default=None, max_length=100)
    language: str = Field(default="en", min_length=2, max_length=10)
from pydantic import ConfigDict, field_validator


class PrescriptionItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    drug: str = Field(min_length=1, max_length=200)
    dose: str = Field(default="", max_length=100)
    freq: str = Field(default="", max_length=100)
    days: int = Field(default=1, ge=1, le=365)


class PatientRecordUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symptoms: list[str] | None = Field(default=None, max_length=100)
    diagnosis: str | None = Field(default=None, max_length=500)
    secondary_diagnoses: list[str] | None = Field(default=None, max_length=100)
    icd10_code: str | None = Field(default=None, max_length=30)
    prescription: list[PrescriptionItem] | None = None
    lab_tests: list[str] | None = Field(default=None, max_length=100)
    follow_up: str | None = Field(default=None, max_length=1000)
    follow_up_date: str | None = Field(default=None, max_length=30)
    notes: str | None = Field(default=None, max_length=10000)
    ambiguous_terms: list[str] | None = Field(default=None, max_length=100)
    custom_fields: dict[str, str] | None = Field(default=None, max_length=50)
    urgency_level: Literal["normal", "urgent", "critical"] | None = None
    transcript: str | None = Field(default=None, max_length=50000)
    @field_validator("custom_fields")
    @classmethod
    def validate_custom_fields(cls, value):
        if value is None:
            return value

        for key, val in value.items():
            if not key.strip():
                raise ValueError("Custom field name cannot be empty")
            if len(key) > 100:
                raise ValueError("Custom field name cannot exceed 100 characters")
            if len(val) > 1000:
                raise ValueError("Custom field value cannot exceed 1000 characters")

        return value
@app.post("/api/auth/login")
def login(data: LoginRequest, db: Session = Depends(get_db)):
    username = data.username.strip()
    password = data.password

    if not username or not isinstance(password, str) or not password:
        raise HTTPException(
            status_code=400,
            detail="Username and password required"
        )

    user = db.query(models.User).filter(
        models.User.username == username
    ).first()

    if not user or not password_hasher.verify(password, user.password):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    token_expiry = datetime.now(timezone.utc) + timedelta(
        minutes=JWT_EXPIRE_MINUTES
    )

    access_token = jwt.encode(
        {
            "sub": str(user.id),
            "exp": token_expiry
        },
        JWT_SECRET,
        algorithm=JWT_ALGORITHM
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.id,
        "username": user.username,
        "role": user.role,
        "display_name": user.display_name,
    }


# ── PATIENTS ──────────────────────────────────

@app.post("/api/patients/register")
def register_patient(
    data: PatientRegisterRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("doctor", "reception"))
):
    if not data.name.strip():
        raise HTTPException(status_code=422, detail="Patient name cannot be empty")
    patient_id = str(uuid.uuid4())
    patient = models.Patient(
        patient_id=patient_id,
        name=data.name.strip(),
        age=data.age,
        language=data.language,
        phone=data.phone.strip() if data.phone and data.phone.strip() else None,
        urgency_level="normal",
        prescription_status="pending",
    )
    db.add(patient)
    db.commit()
    return {"patient_id": patient_id, "message": "Patient registered successfully"}


@app.get("/api/patients")
def list_patients(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(
        require_roles("doctor", "reception", "pharmacy", "lab")
    )
):
    """Return patient lists with department-specific information."""

    URGENCY_ORDER = {"critical": 0, "urgent": 1, "normal": 2}
    patients = db.query(models.Patient).all()

    patients.sort(key=lambda p: (
        URGENCY_ORDER.get(p.urgency_level or "normal", 2),
        -(p.created_at.timestamp() if p.created_at else 0)
    ))

    results = []

    for p in patients:
        if current_user.role == "doctor":
            results.append(p.to_list_item())

        elif current_user.role == "reception":
            results.append({
                "patient_id": p.patient_id,
                "name": p.name,
                "age": p.age,
                "language": p.language,
                "billing_status": p.billing_status or "unpaid",
                "total_fee": p.total_fee or 0,
                "billing_notes": p.billing_notes,
                "created_at": str(p.created_at)
            })

        elif current_user.role == "pharmacy":
            results.append({
                "patient_id": p.patient_id,
                "name": p.name,
                "age": p.age,
                "prescription_status": p.prescription_status or "pending",
                "pharmacy_status": p.pharmacy_status or "pending"
            })

        elif current_user.role == "lab":
            results.append({
                "patient_id": p.patient_id,
                "name": p.name,
                "age": p.age,
                "lab_status": p.lab_status or "pending"
            })

    return results


@app.get("/api/patients/{patient_id}")
def get_patient(
    patient_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(
        require_roles("doctor", "reception", "pharmacy", "lab")
    )
):
    p = db.query(models.Patient).filter(
        models.Patient.patient_id == patient_id
    ).first()

    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")

    if current_user.role == "doctor":
        return p.to_dict()

    if current_user.role == "reception":
        return {
            "patient_id": p.patient_id,
            "name": p.name,
            "age": p.age,
            "language": p.language,
            "billing_status": p.billing_status or "unpaid",
            "total_fee": p.total_fee or 0,
            "billing_notes": p.billing_notes
        }

    if current_user.role == "pharmacy":
        return {
            "patient_id": p.patient_id,
            "name": p.name,
            "age": p.age,
            "diagnosis": p.diagnosis,
            "prescription": (
                json.loads(p.prescription_json or "[]")
                if p.prescription_status == "approved"
                else []
            ),
            "prescription_status": p.prescription_status or "pending",
            "status": {
                "pharmacy": p.pharmacy_status or "pending"
            }
        }

    if current_user.role == "lab":
        return {
            "patient_id": p.patient_id,
            "name": p.name,
            "age": p.age,
            "lab_tests": json.loads(p.lab_tests_json or "[]"),
            "status": {
                "lab": p.lab_status or "pending"
            }
        }

@app.get("/api/patients/{patient_id}/status")
def get_status(
    patient_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(
        require_roles("doctor", "reception", "pharmacy", "lab")
    )
):
    p = db.query(models.Patient).filter(models.Patient.patient_id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    return {
        "pharmacy": p.pharmacy_status,
        "lab": p.lab_status,
        "diagnostics": p.diagnostics_status,
    }

# ── AUDIO TRANSCRIPTION ───────────────────────

@app.post("/api/audio/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(...),
    patient_id: str = Form(...),
    language: str = Form(default="hi"),
    current_user: models.User = Depends(require_roles("doctor")),
):
    audio_bytes = await audio.read()
    if AI_PIPELINE_AVAILABLE:
        try:
            result = transcribe_audio_real(audio_bytes, language)
            return result
        except Exception as e:
            print(f"[Transcribe] Error: {e}")
    return {
        "transcript": "Transcription failed — please type the consultation manually.",
        "language": language,
    }


# ── CONSULTATION ANALYSIS ─────────────────────

@app.post("/api/consultation/analyze")
def analyze_consultation(
        data: ConsultationAnalyzeRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("doctor"))
):
    transcript = data.transcript
    language = data.language
    patient_id = data.patient_id

    if not transcript.strip():
        return _mock_record()

    if AI_PIPELINE_AVAILABLE:
        cached = _cache_get(transcript, language)
        if cached:
            result = cached
        else:
            try:
                result = extract_medical_record_real(transcript, language)
                _cache_put(transcript, language, result)
            except Exception as e:
                print(f"[Analyze] Error: {e}")
                result = _mock_record()
    else:
        result = _mock_record()

    # Auto-detect urgency from AI notes
    urgency = "normal"
    if "URGENT" in (result.get("notes") or "").upper():
        urgency = "urgent"

    # Null out fields the AI didn't actually extract
    result = _nullify_empty(result)

    # If patient_id given, persist urgency + transcript now
    if patient_id:
        p = db.query(models.Patient).filter(
            models.Patient.patient_id == patient_id
        ).first()

        if not p:
            raise HTTPException(status_code=404, detail="Patient not found")

        p.urgency_level = urgency
        p.transcript = transcript
        db.commit()

    result["urgency_level"] = urgency
    return result


def _nullify_empty(record: dict) -> dict:
    """Replace empty strings / empty lists with None so the UI shows null fields."""
    for key, val in record.items():
        if val == "" or val == []:
            record[key] = None
    return record


def _mock_record() -> dict:
    return {
        "symptoms": None,
        "diagnosis": None,
        "secondary_diagnoses": None,
        "icd10_code": None,
        "prescription": None,
        "lab_tests": None,
        "follow_up": None,
        "notes": "Mock — AI pipeline not available",
        "ambiguous_terms": None,
    }


# ── SAVE RECORD ───────────────────────────────

@app.post("/api/patients/{patient_id}/record")
def save_record(
    patient_id: str,
    data: PatientRecordUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("doctor"))
):
    p = db.query(models.Patient).filter(models.Patient.patient_id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    record_data = data.model_dump(exclude_unset=True)

    if "symptoms" in record_data:
        p.symptoms_json = json.dumps(record_data["symptoms"]) if record_data["symptoms"] is not None else None
    if "diagnosis" in record_data:
        p.diagnosis = record_data["diagnosis"] or None
    if "secondary_diagnoses" in record_data:
        p.secondary_diagnoses_json = json.dumps(record_data["secondary_diagnoses"]) if record_data["secondary_diagnoses"] is not None else None
    if "icd10_code" in record_data:
        p.icd10_code = record_data["icd10_code"] or None
    if "prescription" in record_data:
        p.prescription_json = json.dumps(record_data["prescription"]) if record_data["prescription"] is not None else None
    if "lab_tests" in record_data:
        p.lab_tests_json = json.dumps(record_data["lab_tests"]) if record_data["lab_tests"] is not None else None
    if "follow_up" in record_data:
        p.follow_up = record_data["follow_up"] or None
    if "follow_up_date" in record_data:
        p.follow_up_date = record_data["follow_up_date"] or None
    if "notes" in record_data:
        p.notes = record_data["notes"] or None
    if "ambiguous_terms" in record_data:
        p.ambiguous_terms_json = json.dumps(record_data["ambiguous_terms"]) if record_data["ambiguous_terms"] is not None else None
    if "custom_fields" in record_data:
        p.custom_fields_json = json.dumps(record_data["custom_fields"]) if record_data["custom_fields"] is not None else None
    if "urgency_level" in record_data:
        p.urgency_level = record_data["urgency_level"] or "normal"
    if "transcript" in record_data:
        p.transcript = record_data["transcript"] or None

    db.commit()
    return {"message": "Record saved"}


@app.delete("/api/patients/{patient_id}")
def delete_patient(
    patient_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("reception"))
):
    p = db.query(models.Patient).filter(models.Patient.patient_id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    name = p.name
    db.delete(p)
    db.commit()
    return {"message": f"Patient '{name}' deleted"}


@app.delete("/api/patients")
def delete_all_patients(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("reception"))
):
    count = db.query(models.Patient).count()
    db.query(models.Patient).delete()
    db.commit()
    return {"message": f"Deleted {count} patient(s)"}


@app.put("/api/patients/{patient_id}/billing")
def update_billing(
    patient_id: str,
    data: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("reception"))
):
    p = db.query(models.Patient).filter(
        models.Patient.patient_id == patient_id
    ).first()

    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")

    if "billing_status" in data:
        status = data["billing_status"]

        if status not in ("unpaid", "paid"):
            raise HTTPException(
                status_code=400,
                detail="Invalid billing status"
            )

        p.billing_status = status

    if "total_fee" in data:
        fee = data["total_fee"]

        if isinstance(fee, bool) or not isinstance(fee, (int, float)):
            raise HTTPException(
                status_code=422,
                detail="Total fee must be a number"
            )

        if not float(fee).is_integer() or fee < 0 or fee > 100000000:
            raise HTTPException(
                status_code=422,
                detail="Total fee must be a non-negative whole number"
            )

        p.total_fee = int(fee)

    if "billing_notes" in data:
        notes = data["billing_notes"]

        if notes is not None and not isinstance(notes, str):
            raise HTTPException(
                status_code=422,
                detail="Billing notes must be text"
            )

        if notes is not None and len(notes) > 2000:
            raise HTTPException(
                status_code=422,
                detail="Billing notes cannot exceed 2000 characters"
            )

        p.billing_notes = notes or None

    db.commit()

    return {"message": "Billing updated"}


# ── URGENCY ───────────────────────────────────

@app.put("/api/patients/{patient_id}/urgency")
def update_urgency(
    patient_id: str,
    data: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("doctor"))
):
    p = db.query(models.Patient).filter(models.Patient.patient_id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    level = data.get("urgency_level", "normal")
    if level not in ("normal", "urgent", "critical"):
        raise HTTPException(status_code=400, detail="Invalid urgency level")
    p.urgency_level = level
    db.commit()
    return {"message": f"Urgency set to {level}"}


# ── PRESCRIPTION APPROVE / REJECT ─────────────

@app.put("/api/patients/{patient_id}/prescription/approve")
def approve_prescription(
    patient_id: str,
    data: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("doctor"))
):
    p = db.query(models.Patient).filter(models.Patient.patient_id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")

    prescription = data.get("prescription")

    if prescription is None:
        prescription = json.loads(p.prescription_json or "[]")

    if not isinstance(prescription, list):
        raise HTTPException(status_code=400, detail="Invalid prescription format")

    for item in prescription:
        if not isinstance(item, dict):
            raise HTTPException(status_code=400, detail="Invalid prescription item")

        if not str(item.get("drug") or "").strip():
            raise HTTPException(status_code=400, detail="Medicine name is required")

        if not str(item.get("dose") or "").strip() or item["dose"] == "Not specified":
            raise HTTPException(status_code=400, detail="Complete the dosage before approval")

        if not str(item.get("freq") or "").strip() or item["freq"] == "Not specified":
            raise HTTPException(status_code=400, detail="Complete the frequency before approval")

        days = item.get("days")
        if not isinstance(days, int) or isinstance(days, bool) or days <= 0:
            raise HTTPException(status_code=400, detail="Enter a valid duration before approval")

    p.prescription_json = json.dumps(prescription)

    if "follow_up" in data:
        p.follow_up = data["follow_up"] or None
    if "follow_up_date" in data:
        follow_up_date = data["follow_up_date"]

        if follow_up_date in (None, ""):
            p.follow_up_date = None
        elif not isinstance(follow_up_date, str):
            raise HTTPException(status_code=400, detail="Invalid follow-up date")
        else:
            try:
                parsed_date = datetime.strptime(
                    follow_up_date, "%Y-%m-%d"
                ).date()

                if parsed_date.isoformat() != follow_up_date:
                    raise ValueError

            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail="Follow-up date must be in YYYY-MM-DD format"
                )

            p.follow_up_date = follow_up_date

    p.prescription_status = "approved"
    db.commit()

    return {"message": "Prescription approved"}


@app.put("/api/patients/{patient_id}/prescription/reject")
def reject_prescription(
    patient_id: str,
    data: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("doctor"))
):
    p = db.query(models.Patient).filter(models.Patient.patient_id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    p.prescription_status = "rejected"
    reason = data.get("reason", "")

    if not isinstance(reason, str):
        raise HTTPException(status_code=422, detail="Invalid rejection reason")

    if len(reason) > 500:
        raise HTTPException(
            status_code=422,
            detail="Rejection reason cannot exceed 500 characters"
        )

    if reason.strip():
        p.notes = (p.notes or "") + f"\n[Rejected: {reason.strip()}]"
    db.commit()
    return {"message": "Prescription rejected"}


# ── PHARMACY ──────────────────────────────────

@app.put("/api/patients/{patient_id}/pharmacy")
def update_pharmacy(
    patient_id: str,
    data: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("pharmacy"))
):
    p = db.query(models.Patient).filter(models.Patient.patient_id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")

    status = data.get("status", "dispensed")

    if status not in ("pending", "dispensed"):
        raise HTTPException(status_code=400, detail="Invalid status")

    if status == "dispensed" and p.prescription_status != "approved":
        raise HTTPException(
            status_code=403,
            detail="Doctor approval is required before dispensing."
        )

    if status == "dispensed" and not p.prescription_json:
        raise HTTPException(
            status_code=400,
            detail="No prescription is available for dispensing."
        )

    p.pharmacy_status = status
    db.commit()

    return {"message": f"Pharmacy updated to {status}"}


# ── LAB ───────────────────────────────────────

@app.put("/api/patients/{patient_id}/lab")
def update_lab(
    patient_id: str,
    data: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_roles("lab"))
):
    p = db.query(models.Patient).filter(
        models.Patient.patient_id == patient_id
    ).first()

    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")

    status = data.get("status", "results_ready")

    if status not in ("pending", "results_ready"):
        raise HTTPException(status_code=400, detail="Invalid status")

    if "results" in data:
        results = data["results"]

        if not isinstance(results, dict):
            raise HTTPException(
                status_code=422,
                detail="Lab results must be an object"
            )

        if len(results) > 100:
            raise HTTPException(
                status_code=422,
                detail="Maximum 100 lab results are allowed"
            )

        ordered_tests = json.loads(p.lab_tests_json or "[]")

        if not isinstance(ordered_tests, list):
            raise HTTPException(
                status_code=400,
                detail="Invalid ordered lab tests"
            )

        if set(results.keys()) != set(ordered_tests):
            raise HTTPException(
                status_code=422,
                detail="Submitted results must match the ordered lab tests"
            )

        for test, value in results.items():
            if not isinstance(test, str) or not test.strip() or len(test) > 200:
                raise HTTPException(
                    status_code=422,
                    detail="Invalid lab test name"
                )

            if not isinstance(value, str) or not value.strip():
                raise HTTPException(
                    status_code=422,
                    detail="Every lab result must have a value"
                )

            if len(value) > 1000:
                raise HTTPException(
                    status_code=422,
                    detail="Lab result cannot exceed 1000 characters"
                )

        p.lab_results_json = json.dumps(results)

    elif status == "results_ready":
        raise HTTPException(
            status_code=422,
            detail="Lab results are required"
        )

    p.lab_status = status
    db.commit()

    return {"message": f"Lab updated to {status}"}


# ── HEALTH + CACHE ────────────────────────────

@app.get("/api/health")
def health():
    return {
        "status": "ok"
    }


@app.delete("/api/cache/clear")
def clear_cache(
    current_user: models.User = Depends(require_roles("doctor"))
):
    cleared = 0
    if os.path.exists(CACHE_DIR):
        for f in os.listdir(CACHE_DIR):
            if f.endswith(".json"):
                os.remove(os.path.join(CACHE_DIR, f))
                cleared += 1
    return {"message": f"Cleared {cleared} entries"}

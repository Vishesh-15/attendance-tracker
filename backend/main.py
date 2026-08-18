import math
import asyncio
from datetime import datetime
from typing import Optional, Literal

from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from firebase_admin import auth as firebase_auth

from firebase_config import db

app = FastAPI(title="Attendance Tracker API")

# Update this for your deployed frontend URL (same pattern as Plannr)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten to your Firebase Hosting URL in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Auth helper (async-safe, avoids the blocking bug from Plannr) ----------
async def verify_token(authorization: Optional[str] = Header(None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid auth header")
    token = authorization.split(" ")[1]
    try:
        decoded = await asyncio.to_thread(firebase_auth.verify_id_token, token)
        return decoded["uid"]
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


# ---------------------------- Models ----------------------------
class SubjectCreate(BaseModel):
    name: str
    target_percent: float = 75.0
    total_classes: int = 0
    attended_classes: int = 0


class SubjectUpdate(BaseModel):
    name: Optional[str] = None
    target_percent: Optional[float] = None


class MarkAttendance(BaseModel):
    status: Literal["present", "absent"]
    count: int = 1


# ---------------------------- Helpers ----------------------------
def subject_ref(uid: str, subject_id: str):
    return db.collection("users").document(uid).collection("subjects").document(subject_id)


def compute_percent(attended: int, total: int) -> float:
    if total == 0:
        return 0.0
    return round((attended / total) * 100, 2)


def compute_skip_impact(attended: int, total: int, skip_count: int = 1) -> dict:
    """If you skip `skip_count` more classes, what does % become?"""
    new_total = total + skip_count
    new_percent = compute_percent(attended, new_total)
    current_percent = compute_percent(attended, total)
    return {
        "current_percent": current_percent,
        "after_skip_percent": new_percent,
        "drop": round(current_percent - new_percent, 2),
        "classes_skipped": skip_count,
    }


def compute_recovery(attended: int, total: int, target_percent: float) -> dict:
    """How many consecutive classes must be attended to hit target%."""
    current_percent = compute_percent(attended, total)
    if current_percent >= target_percent:
        # also tell them how many they could skip and stay safe
        if target_percent >= 100:
            safe_skips = 0
        else:
            # max total such that attended/new_total*100 >= target
            max_total = math.floor((attended * 100) / target_percent)
            safe_skips = max(max_total - total, 0)
        return {
            "already_on_target": True,
            "classes_needed": 0,
            "safe_skips_available": safe_skips,
            "current_percent": current_percent,
        }
    if target_percent >= 100:
        return {
            "already_on_target": False,
            "classes_needed": None,
            "note": "100% target can't be recovered once a class is missed.",
            "current_percent": current_percent,
        }
    # (attended + x) / (total + x) >= target/100  -> solve for x
    x = (target_percent * total - 100 * attended) / (100 - target_percent)
    classes_needed = max(math.ceil(x), 0)
    return {
        "already_on_target": False,
        "classes_needed": classes_needed,
        "current_percent": current_percent,
        "projected_percent": compute_percent(attended + classes_needed, total + classes_needed),
    }


# ---------------------------- Routes ----------------------------
@app.get("/health")
def health():
    return {"status": "ok", "time": datetime.utcnow().isoformat()}


@app.post("/subjects")
async def create_subject(payload: SubjectCreate, uid: str = Header(..., alias="X-UID")):
    # NOTE: swap X-UID header for verify_token(authorization) once Firebase Auth
    # is wired on the frontend, same as Plannr does it.
    doc_ref = db.collection("users").document(uid).collection("subjects").document()
    data = payload.model_dump()
    data["created_at"] = datetime.utcnow().isoformat()
    await asyncio.to_thread(doc_ref.set, data)
    return {"id": doc_ref.id, **data}


@app.get("/subjects")
async def list_subjects(uid: str = Header(..., alias="X-UID")):
    docs = await asyncio.to_thread(
        lambda: list(db.collection("users").document(uid).collection("subjects").stream())
    )
    result = []
    for d in docs:
        item = d.to_dict()
        item["id"] = d.id
        item["current_percent"] = compute_percent(item.get("attended_classes", 0), item.get("total_classes", 0))
        result.append(item)
    return result


@app.patch("/subjects/{subject_id}")
async def update_subject(subject_id: str, payload: SubjectUpdate, uid: str = Header(..., alias="X-UID")):
    ref = subject_ref(uid, subject_id)
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")
    await asyncio.to_thread(ref.update, updates)
    return {"id": subject_id, **updates}


@app.delete("/subjects/{subject_id}")
async def delete_subject(subject_id: str, uid: str = Header(..., alias="X-UID")):
    await asyncio.to_thread(subject_ref(uid, subject_id).delete)
    return {"deleted": subject_id}


@app.post("/subjects/{subject_id}/mark")
async def mark_attendance(subject_id: str, payload: MarkAttendance, uid: str = Header(..., alias="X-UID")):
    ref = subject_ref(uid, subject_id)
    snap = await asyncio.to_thread(ref.get)
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Subject not found")
    data = snap.to_dict()
    total = data.get("total_classes", 0) + payload.count
    attended = data.get("attended_classes", 0) + (payload.count if payload.status == "present" else 0)
    await asyncio.to_thread(ref.update, {"total_classes": total, "attended_classes": attended})
    return {
        "id": subject_id,
        "total_classes": total,
        "attended_classes": attended,
        "current_percent": compute_percent(attended, total),
    }


@app.get("/subjects/{subject_id}/skip-impact")
async def skip_impact(subject_id: str, skip_count: int = 1, uid: str = Header(..., alias="X-UID")):
    ref = subject_ref(uid, subject_id)
    snap = await asyncio.to_thread(ref.get)
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Subject not found")
    data = snap.to_dict()
    return compute_skip_impact(data.get("attended_classes", 0), data.get("total_classes", 0), skip_count)


@app.get("/subjects/{subject_id}/recovery")
async def recovery(subject_id: str, uid: str = Header(..., alias="X-UID")):
    ref = subject_ref(uid, subject_id)
    snap = await asyncio.to_thread(ref.get)
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Subject not found")
    data = snap.to_dict()
    target = data.get("target_percent", 75.0)
    return compute_recovery(data.get("attended_classes", 0), data.get("total_classes", 0), target)

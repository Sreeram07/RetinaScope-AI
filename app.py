
"""RetinaScope AI: authenticated MongoDB-backed web application."""

import os
import re
from datetime import datetime, timezone
from pathlib import Path

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import DuplicateKeyError

from fastapi import (
    FastAPI, File, Form, HTTPException,
    UploadFile, Request
)
from fastapi.responses import (
    FileResponse, JSONResponse, Response
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr

import service
from report import build_pdf
from mongo_db import users, records, activity_logs, initialize_database
from auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    require_admin
)


# --------------------------------------------------
# APPLICATION SETUP
# --------------------------------------------------

BASE = Path(__file__).parent
DATA = BASE / "data"

(DATA / "uploads").mkdir(parents=True, exist_ok=True)
(DATA / "heatmaps").mkdir(parents=True, exist_ok=True)

initialize_database()

PRED, MODE = service.load_predictor(BASE)

app = FastAPI(title="RetinaScope AI")

app.mount(
    "/static",
    StaticFiles(directory=BASE / "static"),
    name="static"
)


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# --------------------------------------------------
# AUTHENTICATION SETTINGS
# --------------------------------------------------

COOKIE_SECURE = (
    os.getenv("COOKIE_SECURE", "false").lower() == "true"
)

COOKIE_MAX_AGE = (
    int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")) * 60
)


def set_login_cookie(response, user):
    token = create_access_token(
        str(user["_id"]),
        user["role"]
    )

    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=COOKIE_MAX_AGE,
        path="/"
    )


def log_user_activity(user, action, details=None):
    activity_logs.insert_one({
        "user_id": user["_id"],
        "user_email": user.get("email"),
        "user_name": user.get("name"),
        "role": user.get("role"),
        "action": action,
        "details": details or {},
        "created_at": datetime.now(timezone.utc)
    })


def get_user(request):
    return get_current_user(request, users)


def get_admin(request):
    return require_admin(get_user(request))


def get_record_or_404(record_id):
    try:
        oid = ObjectId(record_id)
    except (InvalidId, TypeError):
        raise HTTPException(404, "Record not found")

    rec = records.find_one({"_id": oid})

    if not rec:
        raise HTTPException(404, "Record not found")

    return rec


def can_access_record(user, rec):
    return (
        user.get("role") == "admin"
        or rec.get("user_id") == user["_id"]
    )


# --------------------------------------------------
# CUSTOMER REGISTRATION
# --------------------------------------------------

@app.post("/api/register")
def register(data: RegisterRequest):

    name = data.name.strip()
    email = str(data.email).strip().lower()

    if not name or len(name) > 80:
        raise HTTPException(400, "Enter a valid name")

    if len(data.password) < 12:
        raise HTTPException(
            400,
            "Password must contain at least 12 characters"
        )

    user = {
        "name": name,
        "email": email,
        "password_hash": hash_password(data.password),
        "role": "user",
        "is_active": True,
        "created_at": datetime.now(timezone.utc)
    }

    try:
        result = users.insert_one(user)

    except DuplicateKeyError:
        raise HTTPException(
            409,
            "Email is already registered"
        )

    user["_id"] = result.inserted_id

    log_user_activity(
        user,
        "registration",
        {"message": "Customer account created"}
    )

    return {"message": "Registration successful"}


# --------------------------------------------------
# CUSTOMER LOGIN
# --------------------------------------------------

@app.post("/api/login")
def login(data: LoginRequest):

    email = str(data.email).strip().lower()
    user = users.find_one({"email": email})

    if (
        not user
        or user.get("role") != "user"
        or not user.get("is_active", False)
        or not verify_password(
            data.password,
            user["password_hash"]
        )
    ):
        raise HTTPException(
            401,
            "Invalid email or password"
        )

    response = JSONResponse({
        "message": "Login successful",
        "role": "user",
        "name": user["name"]
    })

    set_login_cookie(response, user)

    log_user_activity(user, "login")

    return response


# --------------------------------------------------
# ADMIN LOGIN
# --------------------------------------------------

@app.post("/api/admin/login")
def admin_login(data: LoginRequest):

    email = str(data.email).strip().lower()
    user = users.find_one({"email": email})

    if (
        not user
        or user.get("role") != "admin"
        or not user.get("is_active", False)
        or not verify_password(
            data.password,
            user["password_hash"]
        )
    ):
        raise HTTPException(
            401,
            "Invalid admin credentials"
        )

    response = JSONResponse({
        "message": "Admin login successful",
        "role": "admin",
        "name": user["name"]
    })

    set_login_cookie(response, user)

    log_user_activity(user, "admin_login")

    return response


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

@app.post("/api/logout")
def logout(request: Request):

    try:
        user = get_user(request)
        log_user_activity(user, "logout")
    except HTTPException:
        pass

    response = JSONResponse({
        "message": "Logged out successfully"
    })

    response.delete_cookie(
        "access_token",
        path="/",
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax"
    )

    return response


# --------------------------------------------------
# CURRENT USER
# --------------------------------------------------

@app.get("/api/me")
def me(request: Request):

    user = get_user(request)

    return {
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "role": user["role"]
    }


# --------------------------------------------------
# FRONTEND
# --------------------------------------------------

@app.get("/")
def index():
    return FileResponse(
        BASE / "static" / "index.html"
    )

@app.get("/admin")
def admin_page():
    return FileResponse(
        BASE / "static" / "admin.html"
    )

@app.get("/api/status")
def status():
    return {"mode": MODE}


# --------------------------------------------------
# CUSTOMER PREDICTION
# --------------------------------------------------

@app.post("/api/predict")
def predict(
    request: Request,
    image: UploadFile = File(...),
    patient_name: str = Form(""),
    age: str = Form(""),
    sex: str = Form(""),
    dm_duration: str = Form(""),
    hba1c: str = Form(""),
    sbp: str = Form(""),
    bmi: str = Form(""),
    notes: str = Form("")
):

    user = get_user(request)

    if user.get("role") != "user":
        raise HTTPException(
            403,
            "Customer account required for scanning"
        )

    raw_bytes = image.file.read()

    form = {
        "patient_name": patient_name,
        "age": age,
        "sex": sex,
        "dm_duration": dm_duration,
        "hba1c": hba1c,
        "sbp": sbp,
        "bmi": bmi,
        "notes": notes
    }

    try:
        result = service.analyze(
            PRED,
            MODE,
            DATA,
            raw_bytes,
            form,
            str(user["_id"])
        )

        log_user_activity(
            user,
            "scan_created",
            {"record_id": result["id"]}
        )

        return result

    except ValueError as error:
        raise HTTPException(
            400,
            str(error)
        )


# --------------------------------------------------
# CUSTOMER SCAN HISTORY
# --------------------------------------------------

@app.get("/api/records")
def list_customer_records(
    request: Request,
    q: str = ""
):

    user = get_user(request)

    if user.get("role") != "user":
        raise HTTPException(
            403,
            "Customer access required"
        )

    query = {"user_id": user["_id"]}

    if q.strip():
        query["patient_name"] = {
            "$regex": re.escape(q.strip()),
            "$options": "i"
        }

    found = records.find(query).sort(
        "created_at", -1
    ).limit(200)

    return [
        service.public(rec)
        for rec in found
    ]


# --------------------------------------------------
# SINGLE SCAN RECORD
# --------------------------------------------------

@app.get("/api/records/{rid}")
def get_customer_record(
    rid: str,
    request: Request
):

    user = get_user(request)
    rec = get_record_or_404(rid)

    if not can_access_record(user, rec):
        raise HTTPException(
            403,
            "You cannot access this scan"
        )

    return service.public(rec)


# --------------------------------------------------
# DELETE SCAN
# --------------------------------------------------

@app.delete("/api/records/{rid}")
def delete_customer_record(
    rid: str,
    request: Request
):

    user = get_user(request)
    rec = get_record_or_404(rid)

    if user.get("role") != "admin":
        if rec.get("user_id") != user["_id"]:
            raise HTTPException(
                403,
                "You cannot delete this scan"
            )

    service.remove_files(DATA, rec)

    records.delete_one({
        "_id": rec["_id"]
    })

    log_user_activity(
        user,
        "scan_deleted",
        {"record_id": str(rec["_id"])}
    )

    return {"deleted": str(rec["_id"])}


# --------------------------------------------------
# PROTECTED IMAGE DELIVERY
# --------------------------------------------------

@app.get("/api/records/{rid}/files/{kind}")
def get_record_image(
    rid: str,
    kind: str,
    request: Request
):

    user = get_user(request)
    rec = get_record_or_404(rid)

    if not can_access_record(user, rec):
        raise HTTPException(
            403,
            "You cannot access this image"
        )

    if kind == "original":
        filename = rec.get("image_file")
        folder = "uploads"

    elif kind == "heatmap":
        filename = rec.get("heatmap_file")
        folder = "heatmaps"

    else:
        raise HTTPException(
            404,
            "Image not found"
        )

    if not filename or Path(filename).name != filename:
        raise HTTPException(
            404,
            "Image not found"
        )

    path = DATA / folder / filename

    if not path.is_file():
        raise HTTPException(
            404,
            "Image file not found"
        )

    return FileResponse(
        path,
        media_type="image/jpeg"
    )


# --------------------------------------------------
# PDF REPORT
# --------------------------------------------------

@app.get("/api/records/{rid}/report.pdf")
def report(
    rid: str,
    request: Request
):

    user = get_user(request)
    rec = get_record_or_404(rid)

    if not can_access_record(user, rec):
        raise HTTPException(
            403,
            "You cannot access this report"
        )

    report_record = dict(rec)
    report_record["id"] = str(rec["_id"])

    pdf = build_pdf(
        report_record,
        DATA
    )

    return Response(
        pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition":
            f'inline; filename="DR_report_{rid}.pdf"'
        }
    )


# --------------------------------------------------
# CUSTOMER STATISTICS
# --------------------------------------------------

def calculate_stats(query):

    pipeline = [
        {"$match": query},
        {
            "$group": {
                "_id": "$grade",
                "count": {"$sum": 1},
                "confidence": {"$avg": "$confidence"}
            }
        }
    ]

    rows = list(records.aggregate(pipeline))

    total = sum(row["count"] for row in rows)

    distribution = [0] * 5
    confidence_total = 0

    for row in rows:
        grade = int(row["_id"])

        if 0 <= grade < 5:
            distribution[grade] = row["count"]
            confidence_total += (
                row["confidence"] or 0
            ) * row["count"]

    referable = sum(distribution[2:])

    average = (
        confidence_total / total
        if total else 0
    )

    return {
        "total": total,
        "distribution": distribution,
        "referable": referable,
        "referable_pct": round(
            100 * referable / total, 1
        ) if total else 0,
        "avg_confidence": round(
            100 * average, 1
        ) if total else 0
    }


@app.get("/api/stats")
def customer_stats(request: Request):

    user = get_user(request)

    if user.get("role") != "user":
        raise HTTPException(
            403,
            "Customer access required"
        )

    return calculate_stats({
        "user_id": user["_id"]
    })


# --------------------------------------------------
# ADMIN DASHBOARD STATISTICS
# --------------------------------------------------

@app.get("/api/admin/stats")
def admin_stats(request: Request):

    admin = get_admin(request)

    total_users = users.count_documents({
        "role": "user"
    })

    active_users = users.count_documents({
        "role": "user",
        "is_active": True
    })

    total_scans = records.count_documents({})

    today = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    today_scans = records.count_documents({
        "created_at": {"$gte": today}
    })

    stats = calculate_stats({})

    log_user_activity(admin, "admin_viewed_dashboard")

    return {
        "total_users": total_users,
        "active_users": active_users,
        "total_scans": total_scans,
        "today_scans": today_scans,
        "distribution": stats["distribution"],
        "referable": stats["referable"],
        "referable_pct": stats["referable_pct"],
        "avg_confidence": stats["avg_confidence"]
    }


# --------------------------------------------------
# ADMIN USER MANAGEMENT
# --------------------------------------------------

@app.get("/api/admin/users")
def admin_users(request: Request):

    admin = get_admin(request)

    found = users.find(
        {},
        {
            "password_hash": 0
        }
    ).sort("created_at", -1).limit(500)

    result = []

    for user in found:

        result.append({
            "id": str(user["_id"]),
            "name": user.get("name", ""),
            "email": user.get("email", ""),
            "role": user.get("role", "user"),
            "is_active": user.get("is_active", False),
            "created_at": (
                user["created_at"].isoformat()
                if isinstance(user.get("created_at"), datetime)
                else None
            ),
            "scan_count": records.count_documents({
                "user_id": user["_id"]
            })
        })

    log_user_activity(admin, "admin_viewed_users")

    return result


# --------------------------------------------------
# ADMIN ACTIVATE / DEACTIVATE USER
# --------------------------------------------------

@app.patch("/api/admin/users/{user_id}/status")
def admin_update_user_status(
    user_id: str,
    request: Request,
    is_active: bool
):

    admin = get_admin(request)

    try:
        oid = ObjectId(user_id)
    except (InvalidId, TypeError):
        raise HTTPException(404, "User not found")

    target = users.find_one({"_id": oid})

    if not target:
        raise HTTPException(404, "User not found")

    if target.get("role") == "admin":
        raise HTTPException(
            403,
            "Administrator accounts cannot be changed here"
        )

    users.update_one(
        {"_id": oid},
        {"$set": {"is_active": is_active}}
    )

    log_user_activity(
        admin,
        "admin_changed_user_status",
        {
            "target_user_id": user_id,
            "is_active": is_active
        }
    )

    return {
        "message": "User status updated",
        "is_active": is_active
    }


# --------------------------------------------------
# ADMIN ALL SCAN RECORDS
# --------------------------------------------------

@app.get("/api/admin/records")
def admin_records(
    request: Request,
    q: str = ""
):

    admin = get_admin(request)

    query = {}

    if q.strip():
        query["patient_name"] = {
            "$regex": re.escape(q.strip()),
            "$options": "i"
        }

    found = records.find(query).sort(
        "created_at", -1
    ).limit(500)

    result = []

    for rec in found:

        public_record = service.public(rec)

        owner = users.find_one(
            {"_id": rec["user_id"]},
            {"name": 1, "email": 1}
        )

        public_record["customer_name"] = (
            owner.get("name", "")
            if owner else "Unknown"
        )

        public_record["customer_email"] = (
            owner.get("email", "")
            if owner else ""
        )

        result.append(public_record)

    log_user_activity(admin, "admin_viewed_records")

    return result


# --------------------------------------------------
# ADMIN ACTIVITY LOGS
# --------------------------------------------------

@app.get("/api/admin/activities")
def admin_activities(
    request: Request
):

    admin = get_admin(request)

    found = activity_logs.find().sort(
        "created_at", -1
    ).limit(300)

    result = []

    for item in found:

        created = item.get("created_at")

        result.append({
            "id": str(item["_id"]),
            "user_id": (
                str(item["user_id"])
                if item.get("user_id") else None
            ),
            "user_name": item.get("user_name", ""),
            "user_email": item.get("user_email", ""),
            "role": item.get("role", ""),
            "action": item.get("action", ""),
            "details": item.get("details", {}),
            "created_at": (
                created.isoformat()
                if isinstance(created, datetime)
                else None
            )
        })

    log_user_activity(admin, "admin_viewed_activities")

    return result

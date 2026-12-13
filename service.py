
"""Core application logic for RetinaScope AI."""

import io
import json
import os
import threading
import uuid

from datetime import datetime, timezone
from pathlib import Path

from bson import ObjectId
from PIL import Image, UnidentifiedImageError

from mongo_db import records
from common import ADVICE, CLINICAL_NOTE, DISCLAIMER


LOCK = threading.Lock()
MAX_BYTES = 15 * 1024 * 1024


def num(s):
    try:
        return None if s is None or str(s).strip() == "" else float(s)
    except ValueError:
        raise ValueError(f"'{s}' is not a number")


def sex_code(s):
    return {"male": 1.0, "female": 0.0}.get(
        (s or "").strip().lower()
    )


def load_predictor(base):
    """Load the trained model or the clearly labelled demo predictor."""

    mode = os.getenv("DR_MODEL", "multimodal")

    ck = Path(base) / "weights" / f"{mode}.pt"
    sc = Path(base) / "weights" / "scaler.pkl"

    if ck.exists() and sc.exists():
        try:
            from predict import DRPredictor

            return DRPredictor(
                str(ck),
                str(sc),
                use_tab=(mode == "multimodal")
            ), "model"

        except Exception as e:
            print(
                f"\n*** Could not load the model ({e}). "
                "Falling back to DEMO mode. ***\n"
            )

    else:
        print(
            "\n*** Weights not found in ./weights: "
            "running in DEMO mode. ***\n"
        )

    from demo import DemoPredictor

    return DemoPredictor(), "demo"


def analyze(pred, mode, data_dir, raw_bytes, form, user_id):
    """Analyze an image and save its result in MongoDB."""

    if len(raw_bytes) > MAX_BYTES:
        raise ValueError("Image is larger than 15 MB")

    try:
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise ValueError("That file is not a readable image")

    clin = {
        "age": num(form.get("age")),
        "sex": sex_code(form.get("sex")),
        "dm_duration": num(form.get("dm_duration")),
        "hba1c": num(form.get("hba1c")),
        "sbp": num(form.get("sbp")),
        "bmi": num(form.get("bmi"))
    }

    # Keep model inference protected by the thread lock.
    with LOCK:
        r = pred.predict(
            img,
            clin,
            heatmap=True,
            shap_values=True
        )

    uid = uuid.uuid4().hex[:12]

    upload_dir = Path(data_dir) / "uploads"
    heatmap_dir = Path(data_dir) / "heatmaps"

    upload_dir.mkdir(parents=True, exist_ok=True)
    heatmap_dir.mkdir(parents=True, exist_ok=True)

    image_name = f"{uid}.jpg"

    stored = img.copy()
    stored.thumbnail((1024, 1024))
    stored.save(upload_dir / image_name, quality=90)

    r["heatmap"].convert("RGB").save(
        heatmap_dir / image_name,
        quality=90
    )

    rec = {
        "user_id": ObjectId(str(user_id)),
        **clin,
        "patient_name": (
            form.get("patient_name") or ""
        ).strip()[:80],
        "notes": (
            form.get("notes") or ""
        ).strip()[:300],
        "grade": int(r["grade"]),
        "label": r["label"],
        "confidence": float(r["confidence"]),
        "probs": r["probabilities"],
        "shap": r.get("shap") or {},
        "image_file": image_name,
        "heatmap_file": image_name,
        "mode": mode,
        "created_at": datetime.now(timezone.utc)
    }

    try:
        result = records.insert_one(rec)
        saved = records.find_one({"_id": result.inserted_id})

        return public(saved)

    except Exception:
        # Avoid leaving unreferenced files if database saving fails.
        remove_files(data_dir, rec)
        raise


def public(rec):
    """Convert a MongoDB scan record into browser-safe JSON."""

    if rec is None:
        return None

    out = dict(rec)

    out["id"] = str(out.pop("_id"))
    out["user_id"] = str(out["user_id"])

    out["probs"] = parse_json(out.get("probs"), [])
    out["shap"] = parse_json(out.get("shap"), {})

    out.pop("image_file", None)
    out.pop("heatmap_file", None)

    out["image_url"] = (
        f"/api/records/{out['id']}/files/original"
    )

    out["heatmap_url"] = (
        f"/api/records/{out['id']}/files/heatmap"
    )

    out["advice"] = ADVICE[int(out["grade"])]
    out["clinical_note"] = CLINICAL_NOTE
    out["disclaimer"] = DISCLAIMER

    if isinstance(out.get("created_at"), datetime):
        out["created_at"] = out["created_at"].isoformat()

    return out


def parse_json(value, fallback):
    """Support both MongoDB native values and legacy JSON strings."""

    if isinstance(value, str):
        try:
            return json.loads(value)
        except (ValueError, TypeError):
            return fallback

    return value if value is not None else fallback


def remove_files(data_dir, rec):
    """Remove image and heatmap files belonging to a scan."""

    for sub, key in (
        ("uploads", "image_file"),
        ("heatmaps", "heatmap_file")
    ):
        filename = rec.get(key)

        if not filename:
            continue

        try:
            (Path(data_dir) / sub / filename).unlink()
        except FileNotFoundError:
            pass

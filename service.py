"""Core application logic (kept separate from the web layer so it can be tested on its own)."""
import io, json, os, threading, uuid
from pathlib import Path
from PIL import Image, UnidentifiedImageError
import db
from common import ADVICE, CLINICAL_NOTE, DISCLAIMER

LOCK = threading.Lock()            # the model's Grad-CAM hooks are not thread-safe
MAX_BYTES = 15 * 1024 * 1024

def num(s):
    try:
        return None if s is None or str(s).strip() == "" else float(s)
    except ValueError:
        raise ValueError(f"'{s}' is not a number")

def sex_code(s):
    return {"male": 1.0, "female": 0.0}.get((s or "").strip().lower())

def load_predictor(base):
    """Real model if weights exist, otherwise the clearly-labelled demo predictor."""
    mode = os.getenv("DR_MODEL", "multimodal")
    ck, sc = Path(base) / "weights" / f"{mode}.pt", Path(base) / "weights" / "scaler.pkl"
    if ck.exists() and sc.exists():
        try:
            from predict import DRPredictor
            return DRPredictor(str(ck), str(sc), use_tab=(mode == "multimodal")), "model"
        except Exception as e:
            print(f"\n*** Could not load the model ({e}). Falling back to DEMO mode. ***\n")
    else:
        print("\n*** Weights not found in ./weights: running in DEMO mode. ***\n")
    from demo import DemoPredictor
    return DemoPredictor(), "demo"

def analyze(pred, mode, db_path, data_dir, raw_bytes, form):
    if len(raw_bytes) > MAX_BYTES: raise ValueError("Image is larger than 15 MB")
    try:
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise ValueError("That file is not a readable image")
    clin = {"age": num(form.get("age")), "sex": sex_code(form.get("sex")), "dm_duration": num(form.get("dm_duration")),
            "hba1c": num(form.get("hba1c")), "sbp": num(form.get("sbp")), "bmi": num(form.get("bmi"))}
    with LOCK:
        r = pred.predict(img, clin, heatmap=True, shap_values=True)
    uid = uuid.uuid4().hex[:12]
    stored = img.copy(); stored.thumbnail((1024, 1024))
    stored.save(Path(data_dir) / "uploads" / f"{uid}.jpg", quality=90)
    r["heatmap"].convert("RGB").save(Path(data_dir) / "heatmaps" / f"{uid}.jpg", quality=90)
    rec = dict(clin, patient_name=(form.get("patient_name") or "").strip()[:80], notes=(form.get("notes") or "").strip()[:300],
               grade=r["grade"], label=r["label"], confidence=r["confidence"], probs=json.dumps(r["probabilities"]),
               shap=json.dumps(r.get("shap") or {}), image_file=f"{uid}.jpg", heatmap_file=f"{uid}.jpg", mode=mode)
    rid = db.insert(db_path, rec)
    return public(db.get(db_path, rid))

def public(rec):
    """Database row -> JSON for the browser."""
    if rec is None: return None
    out = dict(rec)
    out["probs"] = json.loads(rec["probs"]); out["shap"] = json.loads(rec["shap"] or "{}")
    out["image_url"] = f"/files/uploads/{rec['image_file']}"
    out["heatmap_url"] = f"/files/heatmaps/{rec['heatmap_file']}"
    out["advice"] = ADVICE[int(rec["grade"])]
    out["clinical_note"] = CLINICAL_NOTE; out["disclaimer"] = DISCLAIMER
    return out

def remove_files(data_dir, rec):
    for sub, f in (("uploads", rec["image_file"]), ("heatmaps", rec["heatmap_file"])):
        try: (Path(data_dir) / sub / f).unlink()
        except FileNotFoundError: pass

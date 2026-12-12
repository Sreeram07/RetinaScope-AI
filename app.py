"""RetinaScope AI: web app for DR screening support.   Run:  uvicorn app:app --reload"""
from pathlib import Path
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
import db, service
from report import build_pdf

BASE = Path(__file__).parent
DATA = BASE / "data"
(DATA / "uploads").mkdir(parents=True, exist_ok=True); (DATA / "heatmaps").mkdir(parents=True, exist_ok=True)
DB = DATA / "app.db"
db.init(DB)
PRED, MODE = service.load_predictor(BASE)

app = FastAPI(title="RetinaScope AI")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
app.mount("/files", StaticFiles(directory=DATA), name="files")

@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")

@app.get("/api/status")
def status():
    return {"mode": MODE}

@app.post("/api/predict")
def predict(image: UploadFile = File(...), patient_name: str = Form(""), age: str = Form(""), sex: str = Form(""),
            dm_duration: str = Form(""), hba1c: str = Form(""), sbp: str = Form(""), bmi: str = Form(""),
            notes: str = Form("")):
    form = dict(patient_name=patient_name, age=age, sex=sex, dm_duration=dm_duration, hba1c=hba1c, sbp=sbp, bmi=bmi, notes=notes)
    try:
        return service.analyze(PRED, MODE, DB, DATA, image.file.read(), form)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/records")
def records(q: str = ""):
    return [service.public(r) for r in db.list_records(DB, q)]

@app.get("/api/records/{rid}")
def record(rid: int):
    r = db.get(DB, rid)
    if not r: raise HTTPException(404, "Record not found")
    return service.public(r)

@app.delete("/api/records/{rid}")
def delete_record(rid: int):
    r = db.get(DB, rid)
    if not r: raise HTTPException(404, "Record not found")
    service.remove_files(DATA, r); db.delete(DB, rid)
    return {"deleted": rid}

@app.get("/api/records/{rid}/report.pdf")
def report(rid: int):
    r = db.get(DB, rid)
    if not r: raise HTTPException(404, "Record not found")
    return Response(build_pdf(r, DATA), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="DR_report_{rid}.pdf"'})

@app.get("/api/stats")
def stats():
    return db.stats(DB)

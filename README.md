# RetinaScope AI: DR screening support app

Upload a fundus image + clinical details -> DR grade (0-4), confidence, Grad-CAM heatmap, clinical-factor chart,
PDF report, patient history and a dashboard. Data is stored locally in `data/` (SQLite + image files).

## Setup (Windows)
    python -m venv venv
    venv\Scripts\activate
    python -m pip install --upgrade pip
    pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
    pip install pillow pandas numpy matplotlib scikit-learn shap fastapi uvicorn python-multipart reportlab

## Add the trained model
Copy `multimodal.pt`, `image_only.pt`, `scaler.pkl` from Colab into `weights/`.
(Without them the app runs in DEMO MODE: placeholder results, flagged by a red badge and in the PDF.)

## Run
    run.bat            (or:  python -m uvicorn app:app --reload)
Open http://127.0.0.1:8000

Use the image-only model instead:  set DR_MODEL=image_only   (then run)

## Project layout
- `app.py` web API (FastAPI)        - `service.py` core logic (upload -> model -> database)
- `predict.py`, `model.py`, `dataset.py` the model interface from Student A
- `db.py` SQLite storage           - `report.py` PDF report       - `demo.py` placeholder predictor
- `common.py` grade names, advice text, disclaimer, clinical note (edit the text here)
- `static/` the interface (index.html, style.css, app.js)

## Before the demo / for the report
- The clinical branch was trained on random placeholder values (APTOS has no clinical data). The chart note says so.
  After retraining with real clinical data, set `CLINICAL_NOTE = ""` in `common.py`.
- Test accuracy (held-out APTOS, image-only): 0.80, QWK 0.87. Multimodal (random clinical values): 0.75, QWK 0.85.
- It is a decision-support demo, not a medical device. Patient names are stored locally: use fake names for demos.

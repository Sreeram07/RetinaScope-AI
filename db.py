"""SQLite storage for scan records (no external dependencies)."""
import json, sqlite3
from datetime import datetime
from pathlib import Path

SCHEMA = """CREATE TABLE IF NOT EXISTS records(
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, patient_name TEXT, notes TEXT,
    age REAL, sex REAL, dm_duration REAL, hba1c REAL, sbp REAL, bmi REAL,
    grade INTEGER, label TEXT, confidence REAL, probs TEXT, shap TEXT,
    image_file TEXT, heatmap_file TEXT, mode TEXT)"""

def connect(path):
    con = sqlite3.connect(str(path)); con.row_factory = sqlite3.Row; return con

def init(path):
    with connect(path) as con: con.execute(SCHEMA)

def insert(path, rec):
    rec = dict(rec, created_at=datetime.now().strftime("%Y-%m-%d %H:%M"))
    cols = ["created_at", "patient_name", "notes", "age", "sex", "dm_duration", "hba1c", "sbp", "bmi", "grade",
            "label", "confidence", "probs", "shap", "image_file", "heatmap_file", "mode"]
    with connect(path) as con:
        cur = con.execute(f"INSERT INTO records({','.join(cols)}) VALUES({','.join('?'*len(cols))})",
                          [rec.get(c) for c in cols])
        return cur.lastrowid

def get(path, rid):
    with connect(path) as con:
        r = con.execute("SELECT * FROM records WHERE id=?", (rid,)).fetchone()
    return dict(r) if r else None

def list_records(path, q=""):
    with connect(path) as con:
        if q: rows = con.execute("SELECT * FROM records WHERE patient_name LIKE ? ORDER BY id DESC", (f"%{q}%",)).fetchall()
        else: rows = con.execute("SELECT * FROM records ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]

def delete(path, rid):
    with connect(path) as con: con.execute("DELETE FROM records WHERE id=?", (rid,))

def stats(path):
    with connect(path) as con:
        rows = con.execute("SELECT grade, COUNT(*) n, AVG(confidence) c FROM records GROUP BY grade").fetchall()
        total = con.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        avg = con.execute("SELECT AVG(confidence) FROM records").fetchone()[0]
    dist = [0] * 5
    for r in rows: dist[int(r["grade"])] = r["n"]
    referable = sum(dist[2:])
    return {"total": total, "distribution": dist, "referable": referable,
            "referable_pct": round(100 * referable / total, 1) if total else 0,
            "avg_confidence": round(100 * avg, 1) if avg else 0}

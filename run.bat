@echo off
REM Double-click to start the app. Run setup (see README.md) once before this.
if exist venv\Scripts\activate.bat call venv\Scripts\activate.bat
start "" http://127.0.0.1:8000
python -m uvicorn app:app --host 127.0.0.1 --port 8000
pause

# PulseStream Startup Guide (Choose Either Dashboard)

Both dashboards connect to the **same FastAPI backend** and **data generator**.
Run the backend + generator first, then open whichever dashboard you want to use.

---

## 1. Common Setup (Terminal 1 & Terminal 2)

Activate `.venv` in each PowerShell terminal:
```powershell
.\.venv\Scripts\Activate.ps1
```

### Terminal 1: Start FastAPI Backend
```powershell
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

### Terminal 2: Start Event Generator
```powershell
python -m data_generator.generator --rate 5
```

---

## 2. Choose Your Dashboard

### Option A: HTML / CSS / JS Dashboard (Built-in)
No extra command needed — FastAPI serves it directly. Open in browser:
- **URL:** http://127.0.0.1:8000/

### Option B: Streamlit Dashboard (Terminal 3)
First ensure `streamlit` is installed inside `.venv` (`pip install -r requirements.txt`), then run:
```powershell
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m streamlit run streamlit_app/app.py
```
- **URL:** http://localhost:8501/

# Insception — Full-Stack Setup Guide

## Overview

Insception is an Intelligent Hypoglycaemia Prediction system powered by a **5-Agent AI Pipeline**, Digital Twin simulation, Explainability Engine (XAI), and a Voice-powered Health Assistant.

```
insception/
├── backend/                  ← FastAPI backend
│   ├── app/
│   │   ├── main.py           ← App entry point
│   │   ├── agents/
│   │   │   └── pipeline.py   ← 5-Agent pipeline
│   │   ├── api/
│   │   │   └── patients.py   ← REST endpoints
│   │   ├── core/
│   │   │   ├── risk_engine.py ← Hypoglycaemia prediction logic
│   │   │   └── store.py      ← In-memory patient store
│   │   └── models/
│   │       └── schemas.py    ← Pydantic models
│   └── requirements.txt
└── frontend/
    └── index.html            ← Complete frontend (copy from upload)
```

---

## 1. Backend Setup

### Requirements
- Python 3.10+

### Install & Run

```bash
cd insception/backend

# Create virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .venv\Scripts\activate         # Windows

# Install dependencies
pip install -r requirements.txt

# Start the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Server starts at: **http://localhost:8000**

### API Docs

- Swagger UI: http://localhost:8000/docs
- ReDoc:       http://localhost:8000/redoc

---

## 2. Open the UI

**Option A — Recommended (no CORS issues):**

With the backend running, open your browser and go to:
```
http://localhost:8000/app
```
The backend serves the frontend directly. Click **INITIALISE SYSTEM** and it connects automatically.

---

**Option B — Open `frontend/index.html` directly as a file:**

This also works. The connect screen will show a tip about CORS if the fetch is blocked,
then automatically fall back to **Demo Mode** after 2 seconds so you can still explore the UI.

To connect to your live backend from a file:// URL, use a browser extension like
"CORS Unblock" or launch Chrome with `--disable-web-security` flag (dev only):
```bash
# macOS
open -n -a /Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
  --args --user-data-dir=/tmp/insception-dev --disable-web-security

# Linux
google-chrome --disable-web-security --user-data-dir=/tmp/insception-dev
```

---

## 3. API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET    | `/health` | Health check (used by frontend to connect) |
| GET    | `/api/patients/` | List all patients |
| GET    | `/api/patients/{id}` | Get patient by ID |
| POST   | `/api/patients/analyse` | Run 5-agent analysis pipeline |
| DELETE | `/api/patients/{id}` | Delete patient record |

---

## 4. Analysis Request Schema

```json
POST /api/patients/analyse
{
  "patient": {
    "name": "John Doe",
    "patient_id": "PT-001",
    "age": 52,
    "diabetes_type": "type2"
  },
  "vitals": {
    "glucose_mg_dl": 68,
    "glucose_1h_ago_mg_dl": 84,
    "glucose_2h_ago_mg_dl": 102,
    "hba1c_percent": 6.8,
    "heart_rate_bpm": 88,
    "systolic_bp": 128,
    "diastolic_bp": 82
  },
  "lifestyle": {
    "meal_status": "fasting",
    "exercise_status": "post_exercise",
    "sleep_hours": 6,
    "stress_level": 4,
    "recent_hypo_episode": false,
    "alcohol_consumed": false,
    "cgm_active": true
  },
  "medications": {
    "insulin_type": "rapid",
    "insulin_dose_units": 8,
    "minutes_since_insulin": 75,
    "on_sulfonylurea": false,
    "on_metformin": true
  }
}
```

---

## 5. The 5-Agent Pipeline

```
Request
   │
   ▼
Agent 1 · ValidationAgent     — Sanity-checks inputs, flags clinical warnings
   │
   ▼
Agent 2 · MonitoringAgent     — Computes 5-factor weighted risk score (0–100)
   │
   ▼
Agent 3 · PredictionAgent     — Forecasts glucose at 30min & 60min, KPI cards
   │
   ▼
Agent 4 · AlertAgent          — Generates prioritised interventions & anomalies
   │
   ▼
Agent 5 · ContextAgent        — XAI narrative, syndrome detection, timeline
   │
   ▼
Response (AnalysisResponse)
```

### Risk Score Components

| Factor | Weight | Description |
|--------|--------|-------------|
| Glucose Level | 35% | Absolute value vs clinical thresholds |
| Glucose Trend | 25% | Rate of change (mg/dL/min) |
| Insulin Activity | 20% | Peak activity window modelling |
| Lifestyle Factors | 12% | Exercise, alcohol, sleep, stress, recent hypo |
| Patient Profile | 8% | Age, diabetes type, HbA1c, medications |

### Risk Levels

| Score | Level | Action |
|-------|-------|--------|
| 0–19  | SAFE | Continue standard monitoring |
| 20–39 | WATCH | Preventive measures |
| 40–59 | MODERATE | Close monitoring + possible snack |
| 60–79 | HIGH | Urgent carbohydrate intake |
| 80–100 | CRITICAL | Immediate intervention + emergency contact |

---

## 6. Production Deployment

### Replace In-Memory Store
The default store (`app/core/store.py`) is in-memory. For production:

```python
# Use PostgreSQL via SQLAlchemy
# pip install sqlalchemy asyncpg alembic

# Or MongoDB
# pip install motor

# Replace the `store` singleton in store.py
```

### Environment Variables

```env
DATABASE_URL=postgresql+asyncpg://user:pass@localhost/insception
CORS_ORIGINS=https://your-frontend.com
API_KEY=your-secret-key
```

### Docker

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```bash
docker build -t insception-backend .
docker run -p 8000:8000 insception-backend
```

---

## 7. Diabetes Type Options
`type1` `type2` `gestational` `prediabetes` `lada` `mody`

## 8. Insulin Type Options
`rapid` `short` `intermediate` `long` `ultra_long` `mixed` `none`

---

*Insception — SIH 2025 · Agentic AI Health*

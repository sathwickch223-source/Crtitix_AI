"""
Insception — FastAPI Backend
Intelligent Hypoglycaemia Prediction & Digital Twin AI
"""
import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from datetime import datetime, timezone

from app.api.patients import router as patients_router
from app.core.store import store

# ─── App ──────────────────────────────────────────────────────────
app = FastAPI(
    title="Insception API",
    description="Intelligent Hypoglycaemia Prediction with 5-Agent AI Pipeline, Digital Twin, and XAI Engine.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ─── CORS — allow all origins (file://, localhost, any port) ──────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,          # must be False when allow_origins=["*"]
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# ─── Routers ──────────────────────────────────────────────────────
app.include_router(patients_router)


# ─── Health Check (required by frontend connectApp()) ────────────
@app.get("/health", tags=["system"], summary="Health check")
async def health():
    return {
        "status": "ok",
        "version": "1.0.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agents": [
            "ValidationAgent",
            "MonitoringAgent",
            "PredictionAgent",
            "AlertAgent",
            "ContextAgent",
        ],
        "patients_loaded": store.count(),
        "message": "Insception AI system online. 5-agent pipeline ready.",
    }


# ─── Serve Frontend at /app ───────────────────────────────────────
# Resolves to: insception/frontend/index.html (two levels up from app/)
_FRONTEND = Path(__file__).parent.parent.parent.parent / "frontend" / "index.html"

@app.get("/app", tags=["frontend"], summary="Serve the Insception UI")
async def serve_frontend():
    """
    Open http://localhost:8000/app in your browser.
    This avoids file:// CORS issues entirely.
    """
    if _FRONTEND.exists():
        html = _FRONTEND.read_text(encoding="utf-8")
        # Auto-fill the API URL so users don't need to type it
        html = html.replace(
            'value="http://localhost:8000"',
            'value="http://localhost:8000" readonly'
        )
        return HTMLResponse(content=html)
    return HTMLResponse(
        content="<h2>Frontend not found. Place index.html in insception/frontend/</h2>",
        status_code=404
    )


# ─── Root — redirect hint ─────────────────────────────────────────
@app.get("/", tags=["system"])
async def root():
    return {
        "name": "Insception",
        "tagline": "Intelligent Hypoglycaemia Prediction & Digital Twin AI",
        "version": "1.0.0",
        "ui": "http://localhost:8000/app   ← Open this in your browser",
        "docs": "/docs",
        "health": "/health",
        "patients": "/api/patients/",
        "analyse": "POST /api/patients/analyse",
    }


# ─── Global Error Handler ─────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc), "type": type(exc).__name__},
    )

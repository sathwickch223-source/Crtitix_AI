"""
Insception — Patients API Router
Endpoints consumed by the frontend.
"""
from fastapi import APIRouter, HTTPException
from datetime import datetime, timezone

from app.models.schemas import AnalysisRequest, AnalysisResponse, PatientSummary
from app.agents.pipeline import InsceptionPipeline
from app.core.store import store

router = APIRouter(prefix="/api/patients", tags=["patients"])
pipeline = InsceptionPipeline()


@router.get("/", response_model=list[PatientSummary], summary="List all patients with latest analysis")
async def list_patients():
    patients = store.get_all()
    # Map to PatientSummary-compatible dicts
    result = []
    for p in patients:
        result.append({
            "patient_id":    p["patient_id"],
            "patient_name":  p["patient_name"],
            "age":           p.get("age", 0),
            "diabetes_type": p.get("diabetes_type", "type2"),
            "risk_level":    p.get("risk_level", "SAFE"),
            "risk_score":    p.get("risk_score", 0.0),
            "current_glucose": p.get("current_glucose", 0.0),
            "timestamp":     p.get("timestamp", datetime.now(timezone.utc).isoformat()),
            "analysis":      p.get("analysis"),
        })
    return result


@router.get("/{patient_id}", summary="Get a single patient by ID")
async def get_patient(patient_id: str):
    p = store.get(patient_id)
    if not p:
        raise HTTPException(status_code=404, detail=f"Patient {patient_id} not found")
    return p


@router.post("/analyse", summary="Run 5-agent analysis pipeline")
async def analyse_patient(req: AnalysisRequest):
    """
    Run the full Insception 5-agent pipeline:
    ValidationAgent → MonitoringAgent → PredictionAgent → AlertAgent → ContextAgent
    Returns a full AnalysisResponse compatible with the frontend renderer.
    """
    # Run the pipeline
    results = await pipeline.run(req)

    m = results["monitoring"]
    p_res = results["prediction"]
    a_res = results["alert"]
    c_res = results["context"]

    risk_level = m["risk_level"]
    risk_score = m["total_risk_score"]

    # Build full response
    response = {
        "patient_id":    req.patient.patient_id,
        "patient_name":  req.patient.name,
        "age":           req.patient.age,
        "diabetes_type": req.patient.diabetes_type.value,
        "risk_level":    risk_level,
        "risk_score":    risk_score,
        "timestamp":     datetime.now(timezone.utc).isoformat(),
        "analysis": {
            "risk_level":   risk_level,
            "risk_score":   risk_score,
            "clinical_summary": c_res["clinical_summary"],
            "score_breakdown": {
                "total_risk_score":       m["total_risk_score"],
                "risk_level":             risk_level,
                "glucose_trend":          m["glucose_trend"],
                "predicted_glucose_30min": m["predicted_glucose_30min"],
                "predicted_glucose_60min": m["predicted_glucose_60min"],
                "time_to_hypo_minutes":   m["time_to_hypo_minutes"],
                "components":             m["components"],
                "score_explanation":      m["score_explanation"],
                "alert_message":          m["alert_message"],
            },
            "kpis":        p_res["kpis"],
            "info_cards":  p_res["info_cards"],
            "interventions":             a_res["interventions"],
            "dawn_phenomenon_detected":  m.get("dawn_phenomenon_detected", False),
            "somogyi_effect_detected":   m.get("somogyi_effect_detected", False),
            "post_exercise_risk":        m.get("post_exercise_risk", False),
            "anomalies":   a_res["anomalies"],
            "timeline":    c_res["timeline"],
        },
    }

    # Persist
    store.upsert(req.patient.patient_id, {
        **response,
        "current_glucose": req.vitals.glucose_mg_dl,
    })

    return response


@router.delete("/{patient_id}", summary="Remove patient record")
async def delete_patient(patient_id: str):
    deleted = store.delete(patient_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Patient {patient_id} not found")
    return {"deleted": True, "patient_id": patient_id}

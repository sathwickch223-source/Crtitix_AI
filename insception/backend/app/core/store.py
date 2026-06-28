"""
Insception — In-memory Patient Store
For production, replace with a proper database (PostgreSQL, MongoDB, etc.)
"""
from typing import Dict, List, Optional
from datetime import datetime, timezone
import uuid


class PatientStore:
    def __init__(self):
        self._patients: Dict[str, dict] = {}
        self._seed_demo_data()

    def _seed_demo_data(self):
        """Seed with realistic demo patients for immediate dashboard population."""
        demo = [
            {
                "patient_id": "PT-2047",
                "patient_name": "Arjun Mehta",
                "age": 52,
                "diabetes_type": "type2",
                "risk_level": "HIGH",
                "risk_score": 72.5,
                "current_glucose": 64.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "analysis": {
                    "risk_level": "HIGH",
                    "risk_score": 72.5,
                    "clinical_summary": "HIGH risk. Glucose 64 mg/dL — borderline hypoglycaemic with falling trend. Insulin on board.",
                    "score_breakdown": {
                        "total_risk_score": 72.5,
                        "risk_level": "HIGH",
                        "glucose_trend": "FALLING",
                        "predicted_glucose_30min": 55.0,
                        "predicted_glucose_60min": 46.0,
                        "time_to_hypo_minutes": 24.0,
                        "components": [],
                        "score_explanation": "High risk. Glucose near hypo threshold with falling trend.",
                        "alert_message": "HIGH RISK: Glucose declining significantly. Carbohydrate intake recommended.",
                    },
                    "kpis": [],
                    "interventions": [{"priority": "URGENT", "action": "Take 10–15g carbohydrate snack", "reason": "Glucose declining", "timeframe": "30 minutes"}],
                    "dawn_phenomenon_detected": False,
                    "somogyi_effect_detected": False,
                    "post_exercise_risk": False,
                    "anomalies": [],
                    "timeline": [],
                },
            },
            {
                "patient_id": "PT-1983",
                "patient_name": "Priya Sharma",
                "age": 34,
                "diabetes_type": "type1",
                "risk_level": "SAFE",
                "risk_score": 12.0,
                "current_glucose": 112.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "analysis": {
                    "risk_level": "SAFE",
                    "risk_score": 12.0,
                    "clinical_summary": "SAFE. Glucose 112 mg/dL — within target range, stable trend.",
                    "score_breakdown": {
                        "total_risk_score": 12.0,
                        "risk_level": "SAFE",
                        "glucose_trend": "STABLE",
                        "predicted_glucose_30min": 112.0,
                        "predicted_glucose_60min": 111.0,
                        "time_to_hypo_minutes": None,
                        "components": [],
                        "score_explanation": "Low risk. All factors within normal range.",
                        "alert_message": None,
                    },
                    "kpis": [],
                    "interventions": [{"priority": "ROUTINE", "action": "Continue current management", "reason": "Stable", "timeframe": "Ongoing"}],
                    "dawn_phenomenon_detected": False,
                    "somogyi_effect_detected": False,
                    "post_exercise_risk": False,
                    "anomalies": [],
                    "timeline": [],
                },
            },
            {
                "patient_id": "PT-3301",
                "patient_name": "Vikram Nair",
                "age": 67,
                "diabetes_type": "type2",
                "risk_level": "MODERATE",
                "risk_score": 44.0,
                "current_glucose": 88.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "analysis": {
                    "risk_level": "MODERATE",
                    "risk_score": 44.0,
                    "clinical_summary": "MODERATE risk. Glucose 88 mg/dL, elderly patient on sulfonylurea. Watchful monitoring required.",
                    "score_breakdown": {
                        "total_risk_score": 44.0,
                        "risk_level": "MODERATE",
                        "glucose_trend": "FALLING",
                        "predicted_glucose_30min": 80.0,
                        "predicted_glucose_60min": 72.0,
                        "time_to_hypo_minutes": 72.0,
                        "components": [],
                        "score_explanation": "Moderate risk. Age and sulfonylurea elevate baseline risk.",
                        "alert_message": None,
                    },
                    "kpis": [],
                    "interventions": [{"priority": "PREVENTIVE", "action": "Small carbohydrate snack", "reason": "Glucose slowly declining", "timeframe": "45 minutes"}],
                    "dawn_phenomenon_detected": False,
                    "somogyi_effect_detected": False,
                    "post_exercise_risk": False,
                    "anomalies": [],
                    "timeline": [],
                },
            },
        ]
        for p in demo:
            self._patients[p["patient_id"]] = p

    def get_all(self) -> List[dict]:
        return list(self._patients.values())

    def get(self, patient_id: str) -> Optional[dict]:
        return self._patients.get(patient_id)

    def upsert(self, patient_id: str, data: dict) -> dict:
        self._patients[patient_id] = data
        return data

    def delete(self, patient_id: str) -> bool:
        if patient_id in self._patients:
            del self._patients[patient_id]
            return True
        return False

    def count(self) -> int:
        return len(self._patients)


# Singleton store
store = PatientStore()

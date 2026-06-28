"""
Insception — 5-Agent Pipeline

Agent 1: ValidationAgent   — Input sanitation & clinical plausibility
Agent 2: MonitoringAgent   — Real-time risk score computation
Agent 3: PredictionAgent   — Glucose trajectory forecasting
Agent 4: AlertAgent        — Intervention planning & escalation
Agent 5: ContextAgent      — XAI synthesis + Digital Twin narrative
"""
import asyncio
from datetime import datetime, timezone
from typing import Optional
from app.core.risk_engine import compute_risk
from app.models.schemas import AnalysisRequest, AnalysisResponse


# ─── Agent 1: ValidationAgent ────────────────────────────────────
class ValidationAgent:
    name = "ValidationAgent"

    def run(self, req: AnalysisRequest) -> dict:
        warnings = []
        v = req.vitals

        if v.glucose_mg_dl < 40:
            warnings.append("Glucose critically low — verify sensor accuracy.")
        if v.glucose_mg_dl > 400:
            warnings.append("Glucose extremely high — possible DKA. Confirm reading.")
        if v.hba1c_percent and v.hba1c_percent < 5.0:
            warnings.append("HbA1c < 5% — unusually low, check measurement.")
        if v.heart_rate_bpm and v.heart_rate_bpm > 180:
            warnings.append("Heart rate > 180 bpm — consider tachycardia assessment.")
        if req.medications.insulin_dose_units and req.medications.insulin_dose_units > 100:
            warnings.append("Insulin dose > 100 units — confirm intentional.")
        if req.medications.minutes_since_insulin and req.medications.minutes_since_insulin < 0:
            warnings.append("Negative time since insulin — reset to 0.")
            req.medications.minutes_since_insulin = 0

        return {"valid": True, "warnings": warnings, "patient_id": req.patient.patient_id}


# ─── Agent 2: MonitoringAgent ────────────────────────────────────
class MonitoringAgent:
    name = "MonitoringAgent"

    def run(self, req: AnalysisRequest) -> dict:
        v = req.vitals
        ls = req.lifestyle
        med = req.medications
        p = req.patient

        result = compute_risk(
            glucose=v.glucose_mg_dl,
            glucose_1h=v.glucose_1h_ago_mg_dl,
            glucose_2h=v.glucose_2h_ago_mg_dl,
            hba1c=v.hba1c_percent,
            age=p.age,
            diabetes_type=p.diabetes_type.value,
            meal_status=ls.meal_status.value,
            exercise_status=ls.exercise_status.value,
            sleep_hours=ls.sleep_hours,
            stress_level=ls.stress_level,
            recent_hypo=ls.recent_hypo_episode,
            alcohol=ls.alcohol_consumed,
            insulin_type=med.insulin_type.value if med.insulin_type else None,
            insulin_dose=med.insulin_dose_units,
            minutes_since_insulin=med.minutes_since_insulin,
            on_sulfonylurea=med.on_sulfonylurea,
            on_metformin=med.on_metformin,
            heart_rate=v.heart_rate_bpm,
            systolic_bp=v.systolic_bp,
        )
        return result


# ─── Agent 3: PredictionAgent ────────────────────────────────────
class PredictionAgent:
    name = "PredictionAgent"

    def run(self, monitoring_result: dict, req: AnalysisRequest) -> dict:
        g  = req.vitals.glucose_mg_dl
        p30  = monitoring_result["predicted_glucose_30min"]
        p60  = monitoring_result["predicted_glucose_60min"]
        tth  = monitoring_result["time_to_hypo_minutes"]
        trend = monitoring_result["glucose_trend"]

        # Additional: build KPI cards
        rl = monitoring_result["risk_level"]
        risk_score = monitoring_result["total_risk_score"]

        color_map = {
            "CRITICAL": "var(--critical)",
            "HIGH":     "var(--high)",
            "MODERATE": "var(--moderate)",
            "WATCH":    "var(--watch)",
            "SAFE":     "var(--safe)",
        }

        def glucose_color(gv):
            if gv is None: return "var(--t3)"
            if gv < 54:   return "var(--critical)"
            if gv < 70:   return "var(--high)"
            if gv < 80:   return "var(--watch)"
            if gv <= 140: return "var(--safe)"
            return "var(--moderate)"

        trend_arrows = {
            "RAPIDLY_FALLING": "⬇⬇",
            "FALLING":         "↓",
            "STABLE":          "→",
            "RISING":          "↑",
            "RAPIDLY_RISING":  "⬆⬆",
        }

        kpis = [
            {"icon": "🩸", "label": "Glucose Now",   "value": g,          "unit": "mg/dL", "trend": trend_arrows.get(trend, "→"), "color": glucose_color(g)},
            {"icon": "🔮", "label": "In 30 Min",      "value": p30,        "unit": "mg/dL", "trend": "→",                         "color": glucose_color(p30)},
            {"icon": "🔮", "label": "In 60 Min",      "value": p60,        "unit": "mg/dL", "trend": "→",                         "color": glucose_color(p60)},
            {"icon": "📊", "label": "Risk Score",     "value": risk_score, "unit": "/100",  "trend": "",                          "color": color_map.get(rl, "var(--sky)")},
            {"icon": "⏱",  "label": "Time to Hypo",  "value": f"{round(tth)} min" if tth is not None and tth > 0 else ("NOW" if tth == 0 else "No Risk"), "unit": "", "trend": "", "color": color_map.get(rl, "var(--sky)")},
        ]

        if req.vitals.hba1c_percent:
            kpis.append({"icon": "🔬", "label": "HbA1c", "value": req.vitals.hba1c_percent, "unit": "%", "trend": "", "color": "var(--sky)"})
        if req.vitals.heart_rate_bpm:
            hr_color = "var(--high)" if req.vitals.heart_rate_bpm > 100 or req.vitals.heart_rate_bpm < 60 else "var(--safe)"
            kpis.append({"icon": "💓", "label": "Heart Rate", "value": req.vitals.heart_rate_bpm, "unit": "bpm", "trend": "", "color": hr_color})

        info_cards = [
            {"icon": "🔮", "label": "PRED 30MIN", "value": f"{p30} mg/dL"},
            {"icon": "🔮", "label": "PRED 60MIN", "value": f"{p60} mg/dL"},
            {"icon": "⏱",  "label": "TIME TO HYPO", "value": f"{round(tth)} MIN" if tth and tth > 0 else "NOW" if tth == 0 else "NO RISK"},
            {"icon": "📈", "label": "RISK SCORE", "value": f"{round(risk_score)}/100"},
            {"icon": "↕",  "label": "TREND",      "value": trend.replace("_", " ")},
        ]

        return {"kpis": kpis, "info_cards": info_cards, "predictions_valid": True}


# ─── Agent 4: AlertAgent ─────────────────────────────────────────
class AlertAgent:
    name = "AlertAgent"

    INTERVENTIONS = {
        "CRITICAL": [
            {"priority": "IMMEDIATE",   "action": "Consume 15–20g fast-acting glucose (4 glucose tablets, 150ml juice)", "reason": "Severe hypoglycaemia imminent or active", "timeframe": "NOW"},
            {"priority": "IMMEDIATE",   "action": "Sit or lie down safely, do not drive", "reason": "Cognitive impairment risk", "timeframe": "NOW"},
            {"priority": "URGENT",      "action": "Notify emergency contact or call emergency services if alone", "reason": "Patient safety", "timeframe": "2 minutes"},
            {"priority": "ROUTINE",     "action": "Re-check glucose in 15 minutes", "reason": "Confirm recovery", "timeframe": "15 minutes"},
        ],
        "HIGH": [
            {"priority": "URGENT",      "action": "Take 10–15g of fast carbohydrate snack", "reason": "Glucose declining toward hypo", "timeframe": "Within 30 minutes"},
            {"priority": "URGENT",      "action": "Pause or reduce exercise if active", "reason": "Exercise increases glucose consumption", "timeframe": "Immediately"},
            {"priority": "ROUTINE",     "action": "Recheck glucose in 20 minutes", "reason": "Monitor trajectory", "timeframe": "20 minutes"},
        ],
        "MODERATE": [
            {"priority": "PREVENTIVE",  "action": "Consider a small snack (15g carbohydrate) if next meal is > 1hr away", "reason": "Preventive measure", "timeframe": "30–60 minutes"},
            {"priority": "ROUTINE",     "action": "Increase monitoring frequency to every 15 minutes", "reason": "Borderline glucose level", "timeframe": "Ongoing"},
        ],
        "WATCH": [
            {"priority": "PREVENTIVE",  "action": "Ensure upcoming meal is not delayed", "reason": "Glucose trending toward watch zone", "timeframe": "Within 1 hour"},
            {"priority": "ROUTINE",     "action": "Continue standard monitoring", "reason": "Stable but monitor", "timeframe": "Ongoing"},
        ],
        "SAFE": [
            {"priority": "ROUTINE",     "action": "Continue current management plan", "reason": "Glucose within target range", "timeframe": "Ongoing"},
        ],
    }

    def run(self, risk_level: str, monitoring_result: dict, req: AnalysisRequest) -> dict:
        interventions = self.INTERVENTIONS.get(risk_level, self.INTERVENTIONS["SAFE"])

        # Add insulin-specific intervention
        if req.medications.on_sulfonylurea and risk_level in ("HIGH", "CRITICAL"):
            interventions = [{"priority": "URGENT", "action": "Consult prescriber about sulfonylurea dose reduction", "reason": "Sulfonylurea causes unpredictable hypoglycaemia", "timeframe": "Next consultation"}] + list(interventions)

        # Post-exercise specific
        if monitoring_result.get("post_exercise_risk") and risk_level in ("MODERATE", "HIGH", "CRITICAL"):
            interventions.insert(0, {"priority": "URGENT", "action": "Post-exercise hypoglycaemia: consume 15–20g carbohydrate", "reason": "Muscles continue glucose uptake post-exercise", "timeframe": "Immediately"})

        # Build anomalies
        anomalies = []
        if monitoring_result.get("glucose_trend") == "RAPIDLY_FALLING":
            anomalies.append({"name": "Rapid Glucose Drop", "detail": f"Rate: {abs(monitoring_result.get('rate_mg_per_min', 0)):.2f} mg/dL/min — exceeds safe threshold", "severity": "HIGH"})
        if monitoring_result.get("somogyi_effect_detected"):
            anomalies.append({"name": "Somogyi Effect", "detail": "Post-hypoglycaemic rebound hyperglycaemia detected", "severity": "MODERATE"})
        if monitoring_result.get("dawn_phenomenon_detected"):
            anomalies.append({"name": "Dawn Phenomenon", "detail": "Rising glucose in early morning — counter-regulatory hormone surge", "severity": "MODERATE"})

        return {"interventions": interventions, "anomalies": anomalies}


# ─── Agent 5: ContextAgent (XAI + Digital Twin) ──────────────────
class ContextAgent:
    name = "ContextAgent"

    def run(self, monitoring_result: dict, alert_result: dict,
            req: AnalysisRequest, validation_result: dict) -> dict:
        """Build XAI narrative and agent timeline."""

        p  = req.patient
        v  = req.vitals
        ls = req.lifestyle
        rl = monitoring_result["risk_level"]
        rs = monitoring_result["total_risk_score"]
        trend = monitoring_result["glucose_trend"]
        p30 = monitoring_result["predicted_glucose_30min"]
        p60 = monitoring_result["predicted_glucose_60min"]
        tth = monitoring_result["time_to_hypo_minutes"]

        # Clinical summary
        trend_text = trend.replace("_", " ").title()
        summary_parts = [
            f"{rl} risk detected for {p.name} (Age {p.age}, {p.diabetes_type.value.upper()}).",
            f"Current glucose {v.glucose_mg_dl} mg/dL with a {trend_text} trajectory.",
        ]
        if tth is not None and tth <= 60:
            summary_parts.append(f"Hypoglycaemia predicted in ~{round(tth)} min.")
        if monitoring_result.get("somogyi_effect_detected"):
            summary_parts.append("Somogyi effect pattern detected.")
        if monitoring_result.get("dawn_phenomenon_detected"):
            summary_parts.append("Dawn phenomenon signature present.")
        if ls.recent_hypo_episode:
            summary_parts.append("Recent hypoglycaemic episode increases vulnerability.")
        if ls.alcohol_consumed:
            summary_parts.append("Alcohol impairs gluconeogenesis — additional caution required.")
        if req.medications.on_sulfonylurea:
            summary_parts.append("Sulfonylurea therapy potentiates hypoglycaemia risk.")

        clinical_summary = " ".join(summary_parts)

        # Agent timeline
        now_str = datetime.now(timezone.utc).strftime("%H:%M:%S")
        timeline = [
            {"time": now_str, "event": f"ValidationAgent: Input validated. {len(validation_result.get('warnings',[]))} warning(s).", "color": "green"},
            {"time": now_str, "event": f"MonitoringAgent: Risk score {rs}/100 — {rl}", "color": "blue"},
            {"time": now_str, "event": f"PredictionAgent: 30min={p30} mg/dL, 60min={p60} mg/dL", "color": "blue"},
            {"time": now_str, "event": f"AlertAgent: {len(alert_result['interventions'])} intervention(s) planned, {len(alert_result['anomalies'])} anomaly(ies) flagged.", "color": "orange"},
            {"time": now_str, "event": "ContextAgent: XAI synthesis and Digital Twin narrative complete.", "color": "green"},
        ]

        return {"clinical_summary": clinical_summary, "timeline": timeline}


# ─── Pipeline Orchestrator ────────────────────────────────────────
class InsceptionPipeline:
    def __init__(self):
        self.validation  = ValidationAgent()
        self.monitoring  = MonitoringAgent()
        self.prediction  = PredictionAgent()
        self.alert       = AlertAgent()
        self.context     = ContextAgent()

    async def run(self, req: AnalysisRequest) -> dict:
        # Sequential pipeline (can be made parallel where appropriate)
        v_result  = await asyncio.to_thread(self.validation.run, req)
        m_result  = await asyncio.to_thread(self.monitoring.run, req)
        p_result  = await asyncio.to_thread(self.prediction.run, m_result, req)
        a_result  = await asyncio.to_thread(self.alert.run, m_result["risk_level"], m_result, req)
        c_result  = await asyncio.to_thread(self.context.run, m_result, a_result, req, v_result)

        return {
            "validation":  v_result,
            "monitoring":  m_result,
            "prediction":  p_result,
            "alert":       a_result,
            "context":     c_result,
        }

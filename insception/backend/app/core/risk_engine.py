"""
Insception — Core Risk Engine
Hypoglycaemia prediction using a weighted multi-factor scoring model
with clinical rules derived from ADA/EASD guidelines.
"""
from typing import Optional, Tuple
import math

# ─── Clinical Thresholds ──────────────────────────────────────────
HYPO_THRESHOLD      = 70.0   # mg/dL — clinical hypoglycaemia
LEVEL2_HYPO         = 54.0   # mg/dL — severe / Level 2
RAPID_FALL_RATE     = 1.5    # mg/dL/min  (>90 mg/dL/hr)
FALL_RATE           = 0.5    # mg/dL/min  (>30 mg/dL/hr)

# ─── Insulin Peak Activity (minutes post-injection) ──────────────
INSULIN_PEAKS = {
    "rapid":        60,
    "short":       120,
    "intermediate":480,
    "long":        600,
    "ultra_long":  900,
    "mixed":       120,
    "none":          0,
}

INSULIN_DURATIONS = {
    "rapid":       180,
    "short":       360,
    "intermediate":960,
    "long":       1440,
    "ultra_long": 2160,
    "mixed":       720,
    "none":          0,
}


def _glucose_trend(g_now: float, g_1h: Optional[float], g_2h: Optional[float]) -> Tuple[str, float]:
    """
    Returns (trend_label, rate_mg_per_min).
    Prefers 30-min-equivalent rate from 1h delta; falls back to 2h.
    """
    if g_1h is not None:
        delta = g_now - g_1h          # change in 60 min
        rate  = delta / 60.0          # mg/dL per minute
    elif g_2h is not None:
        delta = g_now - g_2h
        rate  = delta / 120.0
    else:
        return "STABLE", 0.0

    if   rate <= -RAPID_FALL_RATE:  return "RAPIDLY_FALLING", rate
    elif rate <= -FALL_RATE:        return "FALLING",          rate
    elif rate >=  RAPID_FALL_RATE:  return "RAPIDLY_RISING",   rate
    elif rate >=  FALL_RATE:        return "RISING",           rate
    else:                            return "STABLE",           rate


def _predict_glucose(g_now: float, rate: float, minutes: int) -> float:
    """Linear extrapolation clamped to physiological range."""
    predicted = g_now + rate * minutes
    return round(max(30.0, min(500.0, predicted)), 1)


def _time_to_hypo(g_now: float, rate: float) -> Optional[float]:
    """Minutes until glucose hits 70 mg/dL. None if not on track."""
    if g_now <= HYPO_THRESHOLD:
        return 0.0
    if rate >= 0:
        return None
    t = (g_now - HYPO_THRESHOLD) / abs(rate)
    return round(t, 1)


def _insulin_activity_factor(insulin_type: Optional[str], dose: Optional[float],
                              minutes_since: Optional[int]) -> float:
    """
    Returns 0–1 representing how near peak activity the patient is.
    Higher = more risk from active insulin.
    """
    if not insulin_type or insulin_type == "none" or not dose:
        return 0.0
    peak = INSULIN_PEAKS.get(insulin_type, 120)
    dur  = INSULIN_DURATIONS.get(insulin_type, 360)
    mins = minutes_since or 0

    if mins > dur:
        return 0.0
    # Bell-curve approximation: peak at `peak`, fades by `dur`
    sigma = dur / 4.0
    activity = math.exp(-0.5 * ((mins - peak) / sigma) ** 2)
    # Scale by dose (normalised to 10u reference)
    dose_factor = min(dose / 10.0, 3.0)
    return min(activity * dose_factor, 1.0)


def _dawn_phenomenon(g_now: float, g_1h: Optional[float], g_2h: Optional[float],
                     insulin_type: Optional[str]) -> bool:
    """
    Dawn phenomenon: glucose rising from ~3-8am due to counter-regulatory hormones.
    Detected via rising trend with no insulin on board.
    Simplified heuristic — backend receives no time-of-day here, so we detect
    the biochemical signature instead: rising glucose despite long-acting insulin.
    """
    if g_1h is None:
        return False
    rising = g_now > g_1h + 15
    long_acting = insulin_type in ("long", "ultra_long")
    return rising and long_acting


def _somogyi_effect(g_now: float, g_1h: Optional[float], g_2h: Optional[float],
                    recent_hypo: bool) -> bool:
    """
    Somogyi: rebound hyperglycaemia after overnight hypo.
    Signature: previous low then bounce upwards.
    """
    if g_1h is None or not recent_hypo:
        return False
    was_low  = g_1h < 80
    now_high = g_now > g_1h + 20
    return was_low and now_high


def compute_risk(
    glucose: float,
    glucose_1h: Optional[float],
    glucose_2h: Optional[float],
    hba1c: Optional[float],
    age: int,
    diabetes_type: str,
    meal_status: str,
    exercise_status: str,
    sleep_hours: Optional[float],
    stress_level: Optional[int],
    recent_hypo: bool,
    alcohol: bool,
    insulin_type: Optional[str],
    insulin_dose: Optional[float],
    minutes_since_insulin: Optional[int],
    on_sulfonylurea: bool,
    on_metformin: bool,
    heart_rate: Optional[int],
    systolic_bp: Optional[int],
) -> dict:
    """
    Five-factor weighted risk model.
    Returns full score breakdown compatible with the frontend schema.
    """
    trend_label, rate = _glucose_trend(glucose, glucose_1h, glucose_2h)
    pred_30  = _predict_glucose(glucose, rate, 30)
    pred_60  = _predict_glucose(glucose, rate, 60)
    time_to  = _time_to_hypo(glucose, rate)
    ins_act  = _insulin_activity_factor(insulin_type, insulin_dose, minutes_since_insulin)

    # ── Component 1: Absolute Glucose Level (weight 0.35) ──────────
    if glucose < 54:
        g_contrib, g_status = 100, "CRITICAL"
    elif glucose < 70:
        g_contrib, g_status = 85,  "HIGH"
    elif glucose < 80:
        g_contrib, g_status = 55,  "HIGH"
    elif glucose < 90:
        g_contrib, g_status = 30,  "MODERATE"
    elif glucose <= 140:
        g_contrib, g_status = 10,  "SAFE"
    elif glucose <= 180:
        g_contrib, g_status = 20,  "WATCH"
    else:
        g_contrib, g_status = 15,  "WATCH"   # Hyper is less our concern here

    g_weight = 0.35
    g_wr = g_contrib * g_weight

    # ── Component 2: Glucose Trend (weight 0.25) ───────────────────
    trend_map = {
        "RAPIDLY_FALLING": (85, "HIGH"),
        "FALLING":         (55, "MODERATE"),
        "STABLE":          (10, "SAFE"),
        "RISING":          (15, "WATCH"),
        "RAPIDLY_RISING":  (20, "WATCH"),
    }
    t_contrib, t_status = trend_map.get(trend_label, (10, "SAFE"))
    t_weight = 0.25
    t_wr = t_contrib * t_weight

    # ── Component 3: Insulin Activity (weight 0.20) ─────────────────
    i_contrib = round(ins_act * 100)
    if on_sulfonylurea:
        i_contrib = min(100, i_contrib + 30)
    i_status = "CRITICAL" if i_contrib > 75 else "HIGH" if i_contrib > 50 else "MODERATE" if i_contrib > 25 else "SAFE"
    i_weight = 0.20
    i_wr = i_contrib * i_weight

    # ── Component 4: Lifestyle Risk (weight 0.12) ───────────────────
    l_contrib = 0
    l_notes = []
    if recent_hypo:        l_contrib += 40; l_notes.append("recent hypo episode")
    if alcohol:            l_contrib += 35; l_notes.append("alcohol consumed")
    if exercise_status in ("intense", "post_exercise"): l_contrib += 25; l_notes.append("high exercise")
    if sleep_hours is not None and sleep_hours < 5:     l_contrib += 15; l_notes.append("sleep deprived")
    if stress_level is not None and stress_level >= 7:  l_contrib += 10; l_notes.append("high stress")
    if meal_status == "fasting":                        l_contrib += 10; l_notes.append("fasting state")
    l_contrib = min(l_contrib, 100)
    l_status = "HIGH" if l_contrib > 60 else "MODERATE" if l_contrib > 30 else "WATCH" if l_contrib > 15 else "SAFE"
    l_weight = 0.12
    l_wr = l_contrib * l_weight

    # ── Component 5: Patient Profile Risk (weight 0.08) ─────────────
    p_contrib = 0
    p_notes   = []
    if diabetes_type == "type1":  p_contrib += 20; p_notes.append("Type 1 DM")
    elif diabetes_type == "lada": p_contrib += 15; p_notes.append("LADA")
    if age >= 70:                 p_contrib += 20; p_notes.append("elderly")
    elif age <= 12:               p_contrib += 15; p_notes.append("paediatric")
    if hba1c is not None and hba1c < 6.5: p_contrib += 15; p_notes.append("tight glycaemic control")
    if on_metformin: p_contrib -= 5
    p_contrib = max(0, min(p_contrib, 100))
    p_status = "MODERATE" if p_contrib > 30 else "WATCH" if p_contrib > 15 else "SAFE"
    p_weight = 0.08
    p_wr = p_contrib * p_weight

    # ── Total Score ─────────────────────────────────────────────────
    total = g_wr + t_wr + i_wr + l_wr + p_wr

    # Boost for imminent hypo
    if time_to is not None and time_to <= 15:
        total = min(100, total * 1.3)
    elif time_to is not None and time_to <= 30:
        total = min(100, total * 1.15)

    total = round(min(100.0, total), 1)

    # ── Risk Level ──────────────────────────────────────────────────
    if   total >= 80: risk_level = "CRITICAL"
    elif total >= 60: risk_level = "HIGH"
    elif total >= 40: risk_level = "MODERATE"
    elif total >= 20: risk_level = "WATCH"
    else:             risk_level = "SAFE"

    # Special override: glucose already in hypo
    if glucose < HYPO_THRESHOLD:
        risk_level = "CRITICAL"
        total = max(total, 85.0)

    # Clinical minimum: 70-80 mg/dL is ADA hypoglycaemia alert zone -> at least MODERATE
    elif glucose < 80 and risk_level in ("SAFE", "WATCH"):
        risk_level = "MODERATE"
        total = max(total, 40.0)

    # ── Alert Message ───────────────────────────────────────────────
    alert_msg = None
    if risk_level == "CRITICAL":
        t_str = f" Estimated {round(time_to)} min until threshold." if time_to else ""
        alert_msg = f"CRITICAL: Severe hypoglycaemia risk.{t_str} Immediate action required."
    elif risk_level == "HIGH":
        alert_msg = "HIGH RISK: Glucose declining significantly. Carbohydrate intake recommended."

    # ── XAI Explanation ─────────────────────────────────────────────
    explanation_parts = [f"Total risk score {total}/100 — {risk_level}."]
    if g_status in ("CRITICAL", "HIGH"):
        explanation_parts.append(f"Glucose {glucose} mg/dL is below/near hypoglycaemic threshold.")
    if trend_label in ("RAPIDLY_FALLING", "FALLING"):
        explanation_parts.append(f"Glucose trend is {trend_label.replace('_', ' ').lower()}.")
    if i_contrib > 40:
        explanation_parts.append("Active insulin on board significantly increases risk.")

    # ── Syndrome Detection ──────────────────────────────────────────
    dawn = _dawn_phenomenon(glucose, glucose_1h, glucose_2h, insulin_type)
    somogyi = _somogyi_effect(glucose, glucose_1h, glucose_2h, recent_hypo)
    post_ex = exercise_status in ("post_exercise", "intense")

    # ── Components list ─────────────────────────────────────────────
    components = [
        {
            "factor": "Glucose Level",
            "contribution": g_contrib,
            "weight": g_weight,
            "weighted_risk": round(g_wr, 1),
            "status": g_status,
            "clinical_note": f"Current glucose {glucose} mg/dL — {'below' if glucose < 70 else 'near' if glucose < 80 else 'within'} safe range"
        },
        {
            "factor": "Glucose Trend",
            "contribution": t_contrib,
            "weight": t_weight,
            "weighted_risk": round(t_wr, 1),
            "status": t_status,
            "clinical_note": f"Trend: {trend_label.replace('_', ' ').title()} ({rate:+.2f} mg/dL/min)"
        },
        {
            "factor": "Insulin Activity",
            "contribution": i_contrib,
            "weight": i_weight,
            "weighted_risk": round(i_wr, 1),
            "status": i_status,
            "clinical_note": f"{'Sulfonylurea adds hypoglycaemic risk. ' if on_sulfonylurea else ''}{f'Insulin activity {round(ins_act*100)}% of peak.' if i_contrib > 0 else 'No significant insulin on board.'}"
        },
        {
            "factor": "Lifestyle Factors",
            "contribution": l_contrib,
            "weight": l_weight,
            "weighted_risk": round(l_wr, 1),
            "status": l_status,
            "clinical_note": ", ".join(l_notes).capitalize() if l_notes else "No significant lifestyle risk factors"
        },
        {
            "factor": "Patient Profile",
            "contribution": p_contrib,
            "weight": p_weight,
            "weighted_risk": round(p_wr, 1),
            "status": p_status,
            "clinical_note": ", ".join(p_notes).capitalize() if p_notes else "Standard risk profile"
        },
    ]

    return {
        "risk_level": risk_level,
        "total_risk_score": total,
        "glucose_trend": trend_label,
        "predicted_glucose_30min": pred_30,
        "predicted_glucose_60min": pred_60,
        "time_to_hypo_minutes": time_to,
        "components": components,
        "score_explanation": " ".join(explanation_parts),
        "alert_message": alert_msg,
        "dawn_phenomenon_detected": dawn,
        "somogyi_effect_detected": somogyi,
        "post_exercise_risk": post_ex,
        "rate_mg_per_min": round(rate, 3),
    }

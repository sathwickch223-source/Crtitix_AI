from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum


class DiabetesType(str, Enum):
    type1 = "type1"
    type2 = "type2"
    gestational = "gestational"
    prediabetes = "prediabetes"
    lada = "lada"
    mody = "mody"


class MealStatus(str, Enum):
    fasting = "fasting"
    post_meal_1h = "post_meal_1h"
    post_meal_2h = "post_meal_2h"
    post_meal_3h = "post_meal_3h"
    pre_meal = "pre_meal"


class ExerciseStatus(str, Enum):
    none = "none"
    light = "light"
    moderate = "moderate"
    intense = "intense"
    post_exercise = "post_exercise"


class InsulinType(str, Enum):
    rapid = "rapid"
    short = "short"
    intermediate = "intermediate"
    long = "long"
    ultra_long = "ultra_long"
    mixed = "mixed"
    none = "none"


# ─── Request Models ───────────────────────────────────────────────

class PatientInfo(BaseModel):
    name: str = Field(default="Patient", description="Patient name")
    patient_id: str = Field(default="PT-000", description="Unique patient ID")
    age: int = Field(ge=1, le=120, description="Age in years")
    diabetes_type: DiabetesType = DiabetesType.type2


class Vitals(BaseModel):
    glucose_mg_dl: float = Field(ge=10, le=600, description="Current glucose mg/dL")
    glucose_1h_ago_mg_dl: Optional[float] = Field(None, ge=10, le=600)
    glucose_2h_ago_mg_dl: Optional[float] = Field(None, ge=10, le=600)
    hba1c_percent: Optional[float] = Field(None, ge=3.0, le=20.0)
    heart_rate_bpm: Optional[int] = Field(None, ge=30, le=250)
    systolic_bp: Optional[int] = Field(None, ge=60, le=280)
    diastolic_bp: Optional[int] = Field(None, ge=30, le=160)


class Lifestyle(BaseModel):
    meal_status: MealStatus = MealStatus.fasting
    exercise_status: ExerciseStatus = ExerciseStatus.none
    sleep_hours: Optional[float] = Field(None, ge=0, le=24)
    stress_level: Optional[int] = Field(None, ge=1, le=10)
    recent_hypo_episode: bool = False
    alcohol_consumed: bool = False
    cgm_active: bool = False


class Medications(BaseModel):
    insulin_type: Optional[InsulinType] = None
    insulin_dose_units: Optional[float] = Field(None, ge=0)
    minutes_since_insulin: Optional[int] = Field(None, ge=0)
    on_sulfonylurea: bool = False
    on_metformin: bool = False


class AnalysisRequest(BaseModel):
    patient: PatientInfo
    vitals: Vitals
    lifestyle: Lifestyle
    medications: Medications


# ─── Response Models ──────────────────────────────────────────────

class RiskLevel(str, Enum):
    SAFE = "SAFE"
    WATCH = "WATCH"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class GlucoseTrend(str, Enum):
    RAPIDLY_FALLING = "RAPIDLY_FALLING"
    FALLING = "FALLING"
    STABLE = "STABLE"
    RISING = "RISING"
    RAPIDLY_RISING = "RAPIDLY_RISING"


class RiskComponent(BaseModel):
    factor: str
    contribution: float
    weight: float
    weighted_risk: float
    status: str
    clinical_note: str


class ScoreBreakdown(BaseModel):
    total_risk_score: float
    risk_level: RiskLevel
    glucose_trend: Optional[GlucoseTrend]
    predicted_glucose_30min: Optional[float]
    predicted_glucose_60min: Optional[float]
    time_to_hypo_minutes: Optional[float]
    components: List[RiskComponent]
    score_explanation: str
    alert_message: Optional[str]


class KPI(BaseModel):
    icon: str
    label: str
    value: float | str
    unit: str
    trend: str
    color: str


class Intervention(BaseModel):
    priority: str
    action: str
    reason: str
    timeframe: str


class Anomaly(BaseModel):
    name: str
    detail: str
    severity: str


class TimelineEvent(BaseModel):
    time: str
    event: str
    color: str


class AnalysisResult(BaseModel):
    risk_level: RiskLevel
    risk_score: float
    clinical_summary: str
    score_breakdown: ScoreBreakdown
    kpis: List[KPI]
    interventions: List[Intervention]
    dawn_phenomenon_detected: bool
    somogyi_effect_detected: bool
    post_exercise_risk: bool
    anomalies: List[Anomaly]
    timeline: List[TimelineEvent]
    info_cards: Optional[List[dict]] = None


class AnalysisResponse(BaseModel):
    patient_id: str
    patient_name: str
    age: int
    diabetes_type: str
    risk_level: RiskLevel
    risk_score: float
    timestamp: str
    analysis: AnalysisResult


class PatientSummary(BaseModel):
    patient_id: str
    patient_name: str
    age: int
    diabetes_type: str
    risk_level: RiskLevel
    risk_score: float
    current_glucose: float
    timestamp: str
    analysis: Optional[AnalysisResult] = None


class HealthResponse(BaseModel):
    status: str
    version: str
    agents: List[str]
    message: str

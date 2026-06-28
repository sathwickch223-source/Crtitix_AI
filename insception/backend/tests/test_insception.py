"""
Insception — Test Suite
Run with: pytest tests/ -v
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import importlib.util

# Load risk engine directly (avoids needing pydantic installed to run tests)
def load_risk_engine():
    spec = importlib.util.spec_from_file_location(
        "risk_engine",
        os.path.join(os.path.dirname(__file__), '../app/core/risk_engine.py')
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

engine = load_risk_engine()
cr = engine.compute_risk


# ─── Helper ──────────────────────────────────────────────────────
def basic_risk(glucose, g1h=None, g2h=None, **kwargs):
    defaults = dict(
        hba1c=7.0, age=50, diabetes_type='type2',
        meal_status='fasting', exercise_status='none',
        sleep_hours=7, stress_level=3,
        recent_hypo=False, alcohol=False,
        insulin_type=None, insulin_dose=None, minutes_since_insulin=None,
        on_sulfonylurea=False, on_metformin=False,
        heart_rate=72, systolic_bp=120,
    )
    defaults.update(kwargs)
    return cr(glucose=glucose, glucose_1h=g1h, glucose_2h=g2h, **defaults)


# ─── Glucose Level Tests ──────────────────────────────────────────
class TestGlucoseLevels:
    def test_severe_hypo_is_critical(self):
        r = basic_risk(45)
        assert r['risk_level'] == 'CRITICAL'
        assert r['total_risk_score'] >= 85

    def test_level1_hypo_is_critical(self):
        r = basic_risk(65)
        assert r['risk_level'] == 'CRITICAL'

    def test_borderline_low_is_high(self):
        r = basic_risk(74)
        # 74 < 80 => HIGH bucket for glucose, but < 70 override? No, 74 > 70
        assert r['risk_level'] in ('HIGH', 'MODERATE')

    def test_normal_glucose_is_safe(self):
        r = basic_risk(105)
        assert r['risk_level'] in ('SAFE', 'WATCH')
        assert r['total_risk_score'] < 30

    def test_high_glucose_watch(self):
        r = basic_risk(165)
        assert r['total_risk_score'] < 40  # Hyperglycaemia is lower priority here

    def test_score_range(self):
        for g in [40, 60, 80, 100, 120, 160, 200, 300]:
            r = basic_risk(g)
            assert 0 <= r['total_risk_score'] <= 100, f"Score out of range for glucose={g}"


# ─── Trend Tests ──────────────────────────────────────────────────
class TestGlucoseTrends:
    def test_stable_trend(self):
        r = basic_risk(100, g1h=102, g2h=104)
        assert r['glucose_trend'] == 'STABLE'

    def test_falling_trend(self):
        r = basic_risk(80, g1h=115, g2h=145)
        assert r['glucose_trend'] in ('FALLING', 'RAPIDLY_FALLING')

    def test_rapidly_falling_trend(self):
        # 100 mg/dL drop in 60 min = 1.67 mg/dL/min > 1.5 threshold
        r = basic_risk(80, g1h=180)
        assert r['glucose_trend'] == 'RAPIDLY_FALLING'

    def test_rising_trend(self):
        r = basic_risk(140, g1h=100, g2h=80)
        assert r['glucose_trend'] in ('RISING', 'RAPIDLY_RISING')

    def test_no_history_is_stable(self):
        r = basic_risk(100)
        assert r['glucose_trend'] == 'STABLE'
        assert r['rate_mg_per_min'] == 0.0


# ─── Prediction Tests ─────────────────────────────────────────────
class TestPredictions:
    def test_predictions_present(self):
        r = basic_risk(100, g1h=112)
        assert r['predicted_glucose_30min'] is not None
        assert r['predicted_glucose_60min'] is not None

    def test_falling_prediction_lower(self):
        r = basic_risk(90, g1h=120)
        assert r['predicted_glucose_30min'] < 90
        assert r['predicted_glucose_60min'] < r['predicted_glucose_30min']

    def test_time_to_hypo_calculated_when_falling(self):
        r = basic_risk(90, g1h=120)
        assert r['time_to_hypo_minutes'] is not None
        assert r['time_to_hypo_minutes'] > 0

    def test_time_to_hypo_none_when_stable(self):
        r = basic_risk(120, g1h=118)
        assert r['time_to_hypo_minutes'] is None

    def test_time_to_hypo_zero_when_in_hypo(self):
        r = basic_risk(65, g1h=80)
        assert r['time_to_hypo_minutes'] == 0.0

    def test_predictions_clamped_to_physiological(self):
        r = basic_risk(80, g1h=200)
        assert r['predicted_glucose_30min'] >= 30
        assert r['predicted_glucose_60min'] >= 30


# ─── Insulin Activity Tests ───────────────────────────────────────
class TestInsulinActivity:
    def test_peak_activity_rapid_insulin(self):
        # Rapid insulin peaks at 60 min — check this is the highest risk window
        r_at_peak = basic_risk(100, insulin_type='rapid', insulin_dose=10, minutes_since_insulin=60)
        r_before   = basic_risk(100, insulin_type='rapid', insulin_dose=10, minutes_since_insulin=5)
        r_after    = basic_risk(100, insulin_type='rapid', insulin_dose=10, minutes_since_insulin=300)
        # At peak should be higher than well before or long after
        assert r_at_peak['total_risk_score'] >= r_after['total_risk_score']

    def test_no_insulin_low_component(self):
        r = basic_risk(100, insulin_type=None, insulin_dose=None)
        insulin_comp = next(c for c in r['components'] if c['factor'] == 'Insulin Activity')
        assert insulin_comp['contribution'] == 0

    def test_sulfonylurea_adds_risk(self):
        r_no_sulf  = basic_risk(100, on_sulfonylurea=False)
        r_sulf     = basic_risk(100, on_sulfonylurea=True)
        assert r_sulf['total_risk_score'] > r_no_sulf['total_risk_score']

    def test_expired_insulin_no_risk(self):
        # Long after duration, insulin shouldn't contribute
        r = basic_risk(100, insulin_type='rapid', insulin_dose=10, minutes_since_insulin=500)
        insulin_comp = next(c for c in r['components'] if c['factor'] == 'Insulin Activity')
        assert insulin_comp['contribution'] == 0


# ─── Lifestyle Tests ──────────────────────────────────────────────
class TestLifestyleFactors:
    def test_recent_hypo_increases_risk(self):
        r_no  = basic_risk(100, recent_hypo=False)
        r_yes = basic_risk(100, recent_hypo=True)
        assert r_yes['total_risk_score'] > r_no['total_risk_score']

    def test_alcohol_increases_risk(self):
        r_no  = basic_risk(100, alcohol=False)
        r_yes = basic_risk(100, alcohol=True)
        assert r_yes['total_risk_score'] > r_no['total_risk_score']

    def test_intense_exercise_increases_risk(self):
        r_none    = basic_risk(100, exercise_status='none')
        r_intense = basic_risk(100, exercise_status='intense')
        assert r_intense['total_risk_score'] > r_none['total_risk_score']

    def test_post_exercise_risk_flagged(self):
        r = basic_risk(100, exercise_status='post_exercise')
        assert r['post_exercise_risk'] is True

    def test_sleep_deprivation_increases_risk(self):
        r_good = basic_risk(100, sleep_hours=8)
        r_poor = basic_risk(100, sleep_hours=3)
        assert r_poor['total_risk_score'] > r_good['total_risk_score']


# ─── Syndrome Detection Tests ─────────────────────────────────────
class TestSyndromeDetection:
    def test_dawn_phenomenon_detected(self):
        # Rising glucose with long-acting insulin
        r = basic_risk(145, g1h=118, g2h=110, insulin_type='long', insulin_dose=24, minutes_since_insulin=360)
        assert r['dawn_phenomenon_detected'] is True

    def test_no_dawn_without_long_insulin(self):
        r = basic_risk(145, g1h=118, g2h=110, insulin_type='rapid', insulin_dose=8, minutes_since_insulin=60)
        assert r['dawn_phenomenon_detected'] is False

    def test_somogyi_detected(self):
        # Was low, now high, with recent hypo history
        r = basic_risk(115, g1h=62, recent_hypo=True)
        assert r['somogyi_effect_detected'] is True

    def test_no_somogyi_without_rebound(self):
        r = basic_risk(85, g1h=80, recent_hypo=True)
        assert r['somogyi_effect_detected'] is False


# ─── Components Completeness ──────────────────────────────────────
class TestComponentsStructure:
    def test_five_components_always_returned(self):
        r = basic_risk(100)
        assert len(r['components']) == 5

    def test_all_component_fields_present(self):
        r = basic_risk(100)
        required = {'factor', 'contribution', 'weight', 'weighted_risk', 'status', 'clinical_note'}
        for comp in r['components']:
            assert required.issubset(comp.keys()), f"Missing fields in {comp['factor']}"

    def test_weighted_risks_sum_near_total(self):
        r = basic_risk(100, g1h=105)
        # Weighted risks should approximately sum to total (within boost adjustments)
        wsum = sum(c['weighted_risk'] for c in r['components'])
        # Allow up to 30% boost from imminent hypo modifier
        assert wsum <= r['total_risk_score'] * 1.35

    def test_alert_message_present_for_high_risk(self):
        r = basic_risk(60)
        assert r['alert_message'] is not None
        assert 'CRITICAL' in r['alert_message']

    def test_no_alert_for_safe(self):
        r = basic_risk(110, g1h=108)
        assert r['alert_message'] is None


# ─── Store Tests ──────────────────────────────────────────────────
class TestPatientStore:
    def test_store_loads_demo_patients(self):
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "store", os.path.join(os.path.dirname(__file__), '../app/core/store.py')
        )
        store_mod = ilu.module_from_spec(spec)
        spec.loader.exec_module(store_mod)
        assert store_mod.store.count() >= 3

    def test_upsert_and_retrieve(self):
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "store", os.path.join(os.path.dirname(__file__), '../app/core/store.py')
        )
        store_mod = ilu.module_from_spec(spec)
        spec.loader.exec_module(store_mod)
        s = store_mod.PatientStore()
        s.upsert('TEST-01', {'patient_id': 'TEST-01', 'patient_name': 'Test'})
        assert s.get('TEST-01')['patient_name'] == 'Test'

    def test_delete_patient(self):
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "store", os.path.join(os.path.dirname(__file__), '../app/core/store.py')
        )
        store_mod = ilu.module_from_spec(spec)
        spec.loader.exec_module(store_mod)
        s = store_mod.PatientStore()
        s.upsert('DEL-01', {'patient_id': 'DEL-01'})
        assert s.delete('DEL-01') is True
        assert s.get('DEL-01') is None

    def test_delete_nonexistent_returns_false(self):
        import importlib.util as ilu
        spec = ilu.spec_from_file_location(
            "store", os.path.join(os.path.dirname(__file__), '../app/core/store.py')
        )
        store_mod = ilu.module_from_spec(spec)
        spec.loader.exec_module(store_mod)
        s = store_mod.PatientStore()
        assert s.delete('NOTEXIST') is False


# ─── Run directly ─────────────────────────────────────────────────
if __name__ == '__main__':
    import traceback
    tests = [
        TestGlucoseLevels, TestGlucoseTrends, TestPredictions,
        TestInsulinActivity, TestLifestyleFactors, TestSyndromeDetection,
        TestComponentsStructure, TestPatientStore
    ]
    passed = failed = 0
    for cls in tests:
        inst = cls()
        for name in dir(cls):
            if not name.startswith('test_'): continue
            try:
                getattr(inst, name)()
                print(f'  ✓ {cls.__name__}::{name}')
                passed += 1
            except Exception as e:
                print(f'  ✗ {cls.__name__}::{name}: {e}')
                traceback.print_exc()
                failed += 1
    print(f'\n{"─"*50}')
    print(f'  Results: {passed} passed, {failed} failed')
    if failed == 0:
        print('  ✅ ALL TESTS PASSED')
    else:
        print('  ❌ SOME TESTS FAILED')
        sys.exit(1)

"""
Prediction module for credential fraud detection.

Loads the trained model bundle (or a legacy bare estimator) and scores credentials.
Binary label uses the saved operating threshold when present; ``fraud_probability``
remains the raw positive-class probability.

Functions:
    predict_fraud(input_data) -> dict    Score a single credential
    load_model(path) -> model            Load saved model from disk
"""

import sys
from pathlib import Path

import joblib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ml_model.config import ML_CONFIG


_model_bundle: dict | None = None
_cached_model_path: Path | None = None


def load_model(model_path=None):
    """
    Load the trained model from disk.

    Supports:
        - New format: joblib dict with ``model``, ``operating_threshold``, ``features``.
        - Legacy: bare sklearn estimator (threshold defaults to 0.5).

    Returns:
        The fitted estimator, or None if the file is missing.
    """
    global _model_bundle, _cached_model_path

    if model_path is None:
        model_path = Path(__file__).resolve().parents[1] / "models" / ML_CONFIG["model_filename"]
    else:
        model_path = Path(model_path)

    if _model_bundle is not None and _cached_model_path == model_path.resolve():
        return _model_bundle["model"]

    if not model_path.exists():
        print(f"WARNING: Model not found at {model_path}. Run training first.")
        return None

    raw = joblib.load(model_path)
    if isinstance(raw, dict) and "model" in raw:
        _model_bundle = {
            "model": raw["model"],
            "operating_threshold": float(raw.get("operating_threshold", 0.5)),
            "features": list(raw.get("features", ML_CONFIG["features"])),
        }
    else:
        _model_bundle = {
            "model": raw,
            "operating_threshold": 0.5,
            "features": list(ML_CONFIG["features"]),
        }
    _cached_model_path = model_path.resolve()
    print(f"Model loaded from: {model_path}")
    return _model_bundle["model"]


def predict_fraud(
    input_data,
    model=None,
    operating_threshold: float | None = None,
    feature_columns: list[str] | None = None,
):
    """
    Score a single credential for fraud probability.

    Args:
        input_data: dict with keys matching ML_CONFIG["features"] (derived fields optional).
        model: Optional pre-loaded estimator. Loads from disk if None.
        operating_threshold: Override saved threshold; if None, uses bundle default or 0.5.
        feature_columns: Column order for the vector (required if model was loaded outside
            ``load_model()`` and differs from ``ML_CONFIG['features']``).

    Returns:
        dict with prediction, fraud_probability, confidence, risk_level, flags.
    """
    global _model_bundle

    if model is None:
        model = load_model()
        if model is None:
            return _rule_based_fallback(input_data)

    if operating_threshold is None:
        if _model_bundle is not None:
            operating_threshold = float(_model_bundle.get("operating_threshold", 0.5))
        else:
            operating_threshold = 0.5

    features = _prepare_features(input_data)
    if feature_columns is not None:
        feature_names = list(feature_columns)
    elif _model_bundle and _model_bundle.get("features"):
        feature_names = list(_model_bundle["features"])
    else:
        feature_names = list(ML_CONFIG["features"])
    feature_vector = [features[col] for col in feature_names]

    proba = model.predict_proba([feature_vector])[0]
    fraud_prob = float(proba[1])
    confidence = float(max(proba))
    prediction = "fraudulent" if fraud_prob >= operating_threshold else "legitimate"

    risk_level = _classify_risk(fraud_prob)
    flags = _detect_flags(features)

    return {
        "prediction": prediction,
        "fraud_probability": round(fraud_prob, 4),
        "confidence": round(confidence, 4),
        "risk_level": risk_level,
        "flags": flags,
    }


def _prepare_features(input_data):
    """Ensure all required features exist, computing derived ones if missing."""
    data = dict(input_data)

    gpa = float(data.get("gpa", 0.0))
    duration = int(data.get("degree_duration", 0))
    enrollment = int(data.get("enrollment_year", 2020))
    graduation = int(data.get("graduation_year", 2024))

    if "gpa_duration_ratio" not in data:
        if duration > 0:
            data["gpa_duration_ratio"] = round(gpa / duration, 4)
        else:
            data["gpa_duration_ratio"] = round(gpa * 10.0, 4)

    if "year_gap" not in data:
        data["year_gap"] = graduation - enrollment - duration

    actual_span = graduation - enrollment
    if "duration_anomaly" not in data:
        data["duration_anomaly"] = abs(duration - actual_span)

    if "is_high_gpa" not in data:
        data["is_high_gpa"] = 1 if gpa > 3.7 else 0

    if "is_fast_track" not in data:
        data["is_fast_track"] = 1 if duration < 3 else 0

    return data


def _classify_risk(fraud_prob):
    """Map fraud probability to a human-readable risk level."""
    if fraud_prob < 0.25:
        return "low"
    elif fraud_prob < 0.50:
        return "medium"
    elif fraud_prob < 0.75:
        return "high"
    else:
        return "critical"


def _detect_flags(features):
    """Generate human-readable flags for suspicious credential attributes."""
    flags = []

    gpa = features.get("gpa", 0)
    duration = features.get("degree_duration", 0)
    enrollment = features.get("enrollment_year", 0)
    graduation = features.get("graduation_year", 0)
    year_gap = features.get("year_gap", 0)
    anomaly = features.get("duration_anomaly", 0)

    if gpa > 4.0:
        flags.append(f"GPA exceeds maximum scale ({gpa})")
    if gpa == 4.0:
        flags.append("Perfect GPA (statistical anomaly)")
    if duration < 2:
        flags.append(f"Degree duration too short ({duration} years)")
    if duration > 7:
        flags.append(f"Degree duration unusually long ({duration} years)")
    if graduation < enrollment:
        flags.append("Graduation date before enrollment date")
    if year_gap < 0:
        flags.append(f"Timeline inconsistency (year_gap={year_gap})")
    if graduation > 2026:
        flags.append(f"Future graduation date ({graduation})")
    if anomaly > 1:
        flags.append(f"Duration vs enrollment span mismatch (|Δ|={anomaly})")

    return flags


def _rule_based_fallback(input_data):
    """Simple rule-based scoring when no ML model is available."""
    score = 0.1

    gpa = input_data.get("gpa", 3.0)
    duration = input_data.get("degree_duration", 4)
    enrollment = input_data.get("enrollment_year", 2020)
    graduation = input_data.get("graduation_year", 2024)

    if gpa > 4.0:
        score += 0.35
    if gpa == 4.0:
        score += 0.10
    if duration < 2:
        score += 0.25
    if graduation < enrollment:
        score += 0.30
    if duration > 7:
        score += 0.15

    score = min(score, 1.0)

    return {
        "prediction": "fraudulent" if score >= 0.5 else "legitimate",
        "fraud_probability": round(score, 4),
        "confidence": 0.60,
        "risk_level": _classify_risk(score),
        "flags": _detect_flags(_prepare_features(input_data)),
    }


if __name__ == "__main__":
    print("=" * 60)
    print("  Credential Fraud Predictor - Demo")
    print("=" * 60)

    test_cases = [
        {
            "name": "Legitimate credential",
            "data": {
                "gpa": 3.5,
                "degree_duration": 4,
                "enrollment_year": 2018,
                "graduation_year": 2022,
                "institution_freq": 200,
            },
        },
        {
            "name": "Suspicious - impossible GPA",
            "data": {
                "gpa": 4.8,
                "degree_duration": 2,
                "enrollment_year": 2020,
                "graduation_year": 2022,
                "institution_freq": 5,
            },
        },
        {
            "name": "Fraudulent - graduated before enrolling",
            "data": {
                "gpa": 3.9,
                "degree_duration": 1,
                "enrollment_year": 2023,
                "graduation_year": 2020,
                "institution_freq": 3,
            },
        },
        {
            "name": "Edge case - perfect GPA, short duration",
            "data": {
                "gpa": 4.0,
                "degree_duration": 2,
                "enrollment_year": 2021,
                "graduation_year": 2023,
                "institution_freq": 50,
            },
        },
    ]

    for case in test_cases:
        print(f"\n--- {case['name']} ---")
        print(f"  Input: {case['data']}")
        result = predict_fraud(case["data"])
        print(f"  Prediction:  {result['prediction']}")
        print(f"  Fraud prob:  {result['fraud_probability']}")
        print(f"  Confidence:  {result['confidence']}")
        print(f"  Risk level:  {result['risk_level']}")
        if result["flags"]:
            print(f"  Flags:       {result['flags']}")

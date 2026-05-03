"""
Explainability for credential fraud predictions.

Rule-based reasons (always available) plus optional SHAP TreeExplainer for
tree models when the ``shap`` package is installed.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

# Project root so ``ml_model`` imports match ``ml_service``
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from ml_model.src.predict import _prepare_features  # noqa: E402

from app.config import settings  # noqa: E402


def _env_float(name: str) -> float:
    """Prefer ``os.environ``; fall back to pydantic ``settings`` (``.env`` is loaded there, not always into ``os``)."""
    raw = os.getenv(name)
    if raw is not None and str(raw).strip() != "":
        return float(raw)
    return float(getattr(settings, name))


def _env_mode() -> str:
    raw = os.getenv("ML_HIGH_RISK_MODE")
    if raw is None or str(raw).strip() == "":
        raw = getattr(settings, "ML_HIGH_RISK_MODE", "reject")
    return str(raw).strip().strip('"').strip("'").lower()


# Institution frequency above typical legitimate bulk in synthetic data → flag tail
_INSTITUTION_FREQ_HIGH_THRESHOLD = 350

# GPA / duration: plausible band for full-time degrees (heuristic)
_RATIO_HIGH_SHORT_PROGRAM = 1.3
_RATIO_LOW_LONG_PROGRAM = 0.48


def get_risk_level(score: float) -> str:
    """
    Map a fraud probability in [0, 1] to an issuance risk band.

    Thresholds: ``os.getenv`` first, else ``settings`` (same as issuance).
    """
    s = float(score)
    lo = _env_float("ML_SAFE_THRESHOLD")
    hi = _env_float("ML_HIGH_RISK_THRESHOLD")
    if s < lo:
        return "Safe"
    if s < hi:
        return "Suspicious"
    return "High Risk"


def resolve_credential_issuance(fraud_score: float) -> dict[str, Any]:
    """
    Issuance policy: thresholds and mode from env (``os.getenv``) with ``settings`` fallback.

    Returns:
        risk_band: "Safe" | "Suspicious" | "High Risk"
        credential_status: "verified" | "flagged" when issuing; "rejected" only when http_reject (403 body)
        http_reject: True only for high band when mode is ``reject``
    """
    ML_SAFE_THRESHOLD = _env_float("ML_SAFE_THRESHOLD")
    ML_HIGH_RISK_THRESHOLD = _env_float("ML_HIGH_RISK_THRESHOLD")
    ML_HIGH_RISK_MODE = _env_mode()

    print("========== DEBUG ==========")
    print("MODE RAW:", ML_HIGH_RISK_MODE)
    print("MODE TYPE:", type(ML_HIGH_RISK_MODE))
    print("SCORE:", fraud_score)
    print("===========================")

    if fraud_score < ML_SAFE_THRESHOLD:
        status = "verified"
        risk_level = "Safe"
        return {"risk_band": risk_level, "credential_status": status, "http_reject": False}

    if fraud_score < ML_HIGH_RISK_THRESHOLD:
        status = "flagged"
        risk_level = "Suspicious"
        return {"risk_band": risk_level, "credential_status": status, "http_reject": False}

    risk_level = "High Risk"
    if ML_HIGH_RISK_MODE == "reject":
        return {"risk_band": risk_level, "credential_status": "rejected", "http_reject": True}

    status = "flagged"
    return {"risk_band": risk_level, "credential_status": status, "http_reject": False}


def explain_prediction(input_data: dict[str, Any], score: float) -> list[str]:
    """
    Rule-based human-readable reasons from raw credential fields.

    Args:
        input_data: Keys include gpa, degree_duration, enrollment_year,
            graduation_year, institution_freq (optional).
        score: Fraud probability in [0, 1] (used for a generic reason if rules are quiet).

    Returns:
        Ordered unique-style reasons (no dedupe here; caller may merge).
    """
    reasons: list[str] = []

    gpa = float(input_data.get("gpa") or 0.0)
    duration = int(input_data.get("degree_duration") or 0)
    enrollment = int(input_data.get("enrollment_year") or 0)
    graduation = int(input_data.get("graduation_year") or 0)
    inst_freq = int(input_data.get("institution_freq") or 0)

    if gpa > 3.8:
        reasons.append("GPA unusually high")

    if duration < 2:
        reasons.append("Degree duration too short")

    if graduation < enrollment:
        reasons.append("Invalid timeline")

    if inst_freq >= _INSTITUTION_FREQ_HIGH_THRESHOLD:
        reasons.append("Unusual institutional activity")

    if duration > 0:
        ratio = gpa / duration
        if ratio > _RATIO_HIGH_SHORT_PROGRAM or (duration >= 5 and ratio < _RATIO_LOW_LONG_PROGRAM):
            reasons.append("Performance-duration mismatch")
    elif gpa > 3.5:
        reasons.append("Performance-duration mismatch")

    if score >= float(settings.ML_SAFE_THRESHOLD) and not reasons:
        reasons.append("Elevated model fraud score without strong single-feature triggers")

    return reasons


def _feature_label(name: str) -> str:
    return {
        "gpa": "GPA",
        "degree_duration": "degree duration",
        "enrollment_year": "enrollment year",
        "graduation_year": "graduation year",
        "institution_freq": "institution frequency",
        "gpa_duration_ratio": "GPA–duration ratio",
        "year_gap": "year gap",
        "is_high_gpa": "high-GPA flag",
        "is_fast_track": "fast-track flag",
        "duration_anomaly": "duration anomaly",
    }.get(name, name.replace("_", " "))


def _shap_tree_reasons(
    model: Any,
    feature_columns: list[str],
    feature_vector: list[float],
    max_reasons: int = 3,
) -> list[str]:
    """Top positive SHAP contributions for the fraud (positive) class, if available."""
    try:
        import shap  # type: ignore[import-untyped]
        from sklearn.ensemble import (
            ExtraTreesClassifier,
            GradientBoostingClassifier,
            RandomForestClassifier,
        )
    except ImportError:
        return []

    if not isinstance(
        model,
        (RandomForestClassifier, ExtraTreesClassifier, GradientBoostingClassifier),
    ):
        return []

    try:
        explainer = shap.TreeExplainer(model)
        x = np.asarray(feature_vector, dtype=np.float64).reshape(1, -1)
        shap_values = explainer.shap_values(x)
        if isinstance(shap_values, list):
            if len(shap_values) < 2:
                return []
            contrib = np.asarray(shap_values[1]).reshape(-1)
        else:
            arr = np.asarray(shap_values)
            if arr.ndim == 3:
                contrib = arr[0, :, 1] if arr.shape[-1] > 1 else arr[0, :, 0]
            else:
                contrib = arr.reshape(-1)

        if contrib.shape[0] != len(feature_columns):
            logger.debug("SHAP length mismatch with feature_columns; skipping SHAP reasons")
            return []

        order = np.argsort(np.abs(contrib))[::-1]
        out: list[str] = []
        for idx in order:
            if len(out) >= max_reasons:
                break
            if float(contrib[idx]) > 0:
                label = _feature_label(feature_columns[int(idx)])
                out.append(f"Model attribution (SHAP): higher fraud signal from {label}")
        return out
    except Exception as exc:
        logger.debug("SHAP explanation skipped: %s", exc)
        return []


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for s in items:
        key = s.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


def predict_dict_flags(result: dict[str, Any]) -> list[str]:
    """Normalize flags list from ``predict_fraud`` output."""
    raw = result.get("flags")
    if isinstance(raw, list):
        return [str(x) for x in raw if x is not None]
    return []


def build_ml_explanation(
    predict_result: dict[str, Any],
    input_data: dict[str, Any],
    *,
    model: Any,
    feature_columns: list[str],
) -> dict[str, Any]:
    """
    Build the API-facing explanation object.

    Merges rule-based ``reasons``, existing model ``flags``, and optional SHAP lines.
    """
    score = float(predict_result.get("fraud_probability", 0.0))
    band = get_risk_level(score)

    prepared = _prepare_features(dict(input_data))
    feature_vector = [float(prepared[col]) for col in feature_columns]

    rule_reasons = explain_prediction(input_data, score)
    flags = predict_dict_flags(predict_result)
    shap_lines = _shap_tree_reasons(model, feature_columns, feature_vector)

    reasons = _dedupe_preserve_order([*rule_reasons, *flags, *shap_lines])

    return {
        "fraud_score": round(score, 4),
        "risk_level": band,
        "reasons": reasons,
        "shap_used": bool(shap_lines),
    }

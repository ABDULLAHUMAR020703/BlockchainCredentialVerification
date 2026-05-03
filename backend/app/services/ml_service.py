"""
ML service -- loads the trained model and runs fraud risk scoring.

Bridges the ml_model package with the FastAPI backend.
Uses predict_fraud() for model-based scoring with a rule-based fallback.

Usage in route handlers:
    from app.services.ml_service import MLService

    ml = MLService()
    result = ml.score_credential({
        "gpa": 3.5,
        "degree_duration": 4,
        "enrollment_year": 2018,
        "graduation_year": 2022,
        "institution_freq": 200,
    })
    # result["fraud_probability"] -> 0.0312
    # result["risk_level"]        -> "low"
    # result["ml_explanation"]    -> { fraud_score, risk_level (Safe/Suspicious/High Risk), reasons, shap_used }
"""

import sys
from pathlib import Path
from typing import Any, Mapping

from app.config import settings

# Add project root so ml_model imports work
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.config import ML_CONFIG


class MLService:
    """Wraps the trained credential-fraud model for FastAPI integration."""

    def __init__(self):
        self.operating_threshold = 0.5
        self.feature_columns: list[str] = list(ML_CONFIG["features"])
        self.model = self._load_model()

    @staticmethod
    def credential_to_ml_feature_dict(
        cred: Mapping[str, Any] | Any,
        ipfs_payload: dict | None = None,
    ) -> dict:
        """
        Map a stored credential row or dict (plus optional IPFS JSON) to predict_fraud input.

        GPA / timeline fields are read from the IPFS JSON when available. When IPFS is
        unavailable, defaults match the issuance route fallbacks in ``credentials.py``.
        """
        _ = cred
        if ipfs_payload is not None:
            p = ipfs_payload
            return {
                "gpa": float(p.get("gpa") or 0.0),
                "degree_duration": int(p.get("degree_duration") or 0),
                "enrollment_year": int(p.get("enrollment_year") or 2020),
                "graduation_year": int(p.get("graduation_year") or 2024),
                "institution_freq": int(p.get("institution_freq") or 1),
            }
        return {
            "gpa": 0.0,
            "degree_duration": 0,
            "enrollment_year": 2020,
            "graduation_year": 2024,
            "institution_freq": 1,
        }

    def _load_model(self):
        """Load joblib bundle (model + threshold) or legacy estimator."""
        model_path = Path(settings.ML_MODEL_PATH)
        if not model_path.exists():
            return None
        import joblib

        raw = joblib.load(model_path)
        if isinstance(raw, dict) and "model" in raw:
            self.operating_threshold = float(raw.get("operating_threshold", 0.5))
            feats = raw.get("features")
            if feats:
                self.feature_columns = list(feats)
            return raw["model"]
        self.operating_threshold = 0.5
        self.feature_columns = list(ML_CONFIG["features"])
        return raw

    def score_credential(self, credential_data: dict) -> dict:
        """
        Score a credential for fraud probability.

        Args:
            credential_data: dict with academic credential fields:
                - gpa (float)
                - degree_duration (int)
                - enrollment_year (int)
                - graduation_year (int)
                - institution_freq (int)  [optional, defaults to 1]

        Returns:
            dict with keys:
                prediction (str):         "legitimate" or "fraudulent"
                fraud_probability (float): 0.0 to 1.0
                fraud_score (float):      alias of fraud_probability (API / demos)
                confidence (float):        model confidence
                risk_level (str):          "low" / "medium" / "high" / "critical"
                flags (list[str]):         human-readable fraud indicators
                ml_explanation (dict):     fraud_score, risk_level (title case), reasons, shap_used
        """
        from ml_model.src.predict import predict_fraud

        from app.services.ai_service import build_ml_explanation

        result = predict_fraud(
            credential_data,
            model=self.model,
            operating_threshold=self.operating_threshold,
            feature_columns=self.feature_columns,
        )
        result["fraud_score"] = result["fraud_probability"]
        result["ml_explanation"] = build_ml_explanation(
            result,
            credential_data,
            model=self.model,
            feature_columns=self.feature_columns,
        )
        return result

    def predict_risk(self, credential_data: dict) -> tuple:
        """
        Convenience method returning (risk_score, confidence).

        Backward-compatible with existing route handlers.
        """
        result = self.score_credential(credential_data)
        return result["fraud_probability"], result["confidence"]

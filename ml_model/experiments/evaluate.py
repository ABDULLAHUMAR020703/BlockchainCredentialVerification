"""
Metrics, confusion matrix, and feature importance reporting.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def _positive_proba(model: Any, X: np.ndarray) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(X)
        return proba[:, 1] if proba.shape[1] > 1 else proba.ravel()
    z = np.asarray(model.decision_function(X), dtype=float).ravel()
    return 1.0 / (1.0 + np.exp(-np.clip(z, -50, 50)))


def compute_metrics(model: Any, X_test: np.ndarray, y_test: np.ndarray) -> dict[str, float]:
    y_pred = model.predict(X_test)
    y_proba = _positive_proba(model, X_test)
    return {
        "accuracy": float(accuracy_score(y_test, y_pred)),
        "precision": float(precision_score(y_test, y_pred, zero_division=0)),
        "recall": float(recall_score(y_test, y_pred, zero_division=0)),
        "f1_score": float(f1_score(y_test, y_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_test, y_proba)),
    }


def feature_importance_dict(model: Any, feature_names: list[str]) -> dict[str, float] | None:
    if hasattr(model, "feature_importances_"):
        return {n: float(v) for n, v in zip(feature_names, model.feature_importances_, strict=True)}
    if hasattr(model, "named_steps") and "lr" in getattr(model, "named_steps", {}):
        lr = model.named_steps["lr"]
        if hasattr(lr, "coef_"):
            coef = np.abs(lr.coef_.ravel())
            s = float(coef.sum()) or 1.0
            return {n: float(c) / s for n, c in zip(feature_names, coef, strict=True)}
    return None


def print_report(
    model: Any,
    X_test: np.ndarray,
    y_test: np.ndarray,
    feature_names: list[str],
    train_seconds: float | None = None,
) -> dict[str, Any]:
    metrics = compute_metrics(model, X_test, y_test)
    y_pred = model.predict(X_test)

    print("\n" + "=" * 60)
    print("  Evaluation")
    print("=" * 60)
    if train_seconds is not None:
        print(f"  Training time: {train_seconds:.2f}s")
    for k, v in metrics.items():
        print(f"  {k:>12s}: {v:.4f}")

    print("\n  Confusion matrix (rows=true [legit, fraud], cols=pred):")
    cm = confusion_matrix(y_test, y_pred)
    print(f"    {cm}")

    print("\n  Classification report:")
    print(
        classification_report(
            y_test,
            y_pred,
            target_names=["legit (0)", "fraud (1)"],
            digits=4,
            zero_division=0,
        )
    )

    fi = feature_importance_dict(model, feature_names)
    if fi:
        print("  Feature importance (or |coef| share for LR):")
        for name, val in sorted(fi.items(), key=lambda x: -x[1])[:12]:
            bar = "#" * min(40, int(val * 80))
            print(f"    {name:>22s}  {val:.4f}  {bar}")
    else:
        print("  (No feature importance available for this estimator.)")

    out = {"metrics": metrics, "confusion_matrix": cm.tolist()}
    if fi:
        out["feature_importance"] = fi
    return out


def save_results_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"[OK] Metrics saved: {path}")

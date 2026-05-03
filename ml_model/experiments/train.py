"""
Model training utilities for the experiment CLI.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from ml_model.config import ML_CONFIG

ModelKind = Literal["rf", "lr", "dt"]


def feature_matrix(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, list[str]]:
    cols = list(ML_CONFIG["features"])
    X = df[cols].to_numpy(dtype=float)
    y = df[ML_CONFIG["target"]].to_numpy(dtype=int)
    return X, y, cols


def _stratify_target(y: np.ndarray) -> np.ndarray | None:
    if len(np.unique(y)) < 2:
        return None
    counts = np.bincount(y.astype(int))
    if counts.min() < 2:
        return None
    return y


def build_estimator(
    kind: ModelKind,
    n_estimators: int,
    class_weight_balanced: bool,
) -> Any:
    cw = "balanced" if class_weight_balanced else None
    if kind == "rf":
        return RandomForestClassifier(
            n_estimators=max(10, int(n_estimators)),
            max_depth=ML_CONFIG.get("max_depth", 16),
            min_samples_split=ML_CONFIG.get("min_samples_split", 5),
            min_samples_leaf=ML_CONFIG.get("min_samples_leaf", 2),
            random_state=ML_CONFIG["random_state"],
            class_weight=cw,
            n_jobs=-1,
        )
    if kind == "lr":
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "lr",
                    LogisticRegression(
                        max_iter=4000,
                        class_weight=cw,
                        random_state=ML_CONFIG["random_state"],
                        solver="lbfgs",
                    ),
                ),
            ]
        )
    return DecisionTreeClassifier(
        max_depth=18,
        min_samples_leaf=4,
        class_weight=cw,
        random_state=ML_CONFIG["random_state"],
    )


def train_on_dataframe(
    df: pd.DataFrame,
    kind: ModelKind,
    n_estimators: int,
    class_weight_balanced: bool,
) -> dict[str, Any]:
    """
    Train/test split, fit model, return bundle for evaluation.

    Keys: model, X_train, X_test, y_train, y_test, feature_names, train_seconds
    """
    X, y, names = feature_matrix(df)
    strat = _stratify_target(y)
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=ML_CONFIG["test_size"],
        random_state=ML_CONFIG["random_state"],
        stratify=strat,
    )
    model = build_estimator(kind, n_estimators, class_weight_balanced)
    t0 = time.perf_counter()
    model.fit(X_train, y_train)
    elapsed = time.perf_counter() - t0
    return {
        "model": model,
        "X_train": X_train,
        "X_test": X_test,
        "y_train": y_train,
        "y_test": y_test,
        "feature_names": names,
        "train_seconds": elapsed,
    }


def save_model(model: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, path)
    print(f"[OK] Model saved: {path}")

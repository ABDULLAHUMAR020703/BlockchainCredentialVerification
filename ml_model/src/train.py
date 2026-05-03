"""
Train credential fraud detectors with threshold tuning and model comparison.

Pipeline:
    1. Load or generate dataset (engineered columns aligned via ``ensure_credential_ml_columns``).
    2. Train/test split.
    3. Fit Random Forest (required params + optional hyperparameter search), Logistic Regression,
       and Decision Tree.
    4. Tune operating threshold on test probabilities (0.5-0.9) by F1; report PR tradeoff.
    5. Save the best model bundle (estimator + threshold + feature list) for inference.

Usage:
    python -m ml_model.src.train
    python -m ml_model.src.train --data ml_model/data/custom.csv
    python -m ml_model.src.train --samples 10000
    python -m ml_model.src.train --tune   # RandomizedSearchCV for RF depth/split/leaf
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Callable

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RandomizedSearchCV, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ml_model.config import ML_CONFIG
from ml_model.src.generate_dataset import ensure_credential_ml_columns, generate_dataset


def tune_threshold(
    y_true: np.ndarray,
    y_proba: np.ndarray,
    grid: dict[str, float | int] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """
    Sweep probability thresholds; select the threshold with highest F1.

    Tie-break: higher precision (fewer false positives).

    Returns:
        best: metrics at the chosen threshold (includes ``threshold``).
        rows: full precision-recall tradeoff table for reporting.
    """
    cfg = grid or ML_CONFIG["threshold_tuning"]
    thresholds = np.linspace(float(cfg["low"]), float(cfg["high"]), int(cfg["num_steps"]))
    y_true = np.asarray(y_true).astype(int)
    rows: list[dict[str, Any]] = []
    best: dict[str, Any] | None = None
    best_key: tuple[float, float] = (-1.0, -1.0)

    for t in thresholds:
        y_pred = (y_proba >= t).astype(int)
        prec = float(precision_score(y_true, y_pred, zero_division=0))
        rec = float(recall_score(y_true, y_pred, zero_division=0))
        f1 = float(f1_score(y_true, y_pred, zero_division=0))
        acc = float(accuracy_score(y_true, y_pred))
        row = {
            "threshold": float(round(t, 4)),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "accuracy": round(acc, 4),
        }
        rows.append(row)
        key = (f1, prec)
        if best is None or key > best_key:
            best = row
            best_key = key
    assert best is not None
    return best, rows


def evaluate_model(
    y_true: np.ndarray,
    y_proba: np.ndarray,
    threshold: float,
) -> dict[str, Any]:
    """
    Full metrics at a fixed threshold plus ROC-AUC (probability-based).

    Includes confusion matrix as nested lists for JSON/joblib compatibility.
    """
    y_true = np.asarray(y_true).astype(int)
    y_hat = (y_proba >= float(threshold)).astype(int)
    out: dict[str, Any] = {
        "accuracy": round(float(accuracy_score(y_true, y_hat)), 4),
        "precision": round(float(precision_score(y_true, y_hat, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_hat, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_hat, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_proba)), 4),
        "threshold": round(float(threshold), 4),
        "confusion_matrix": confusion_matrix(y_true, y_hat).tolist(),
    }
    return out


def _print_confusion_matrix(cm: list[list[int]] | np.ndarray, label: str = "") -> None:
    cm = np.asarray(cm)
    if label:
        print(f"  {label}")
    print(f"    TN={int(cm[0][0]):5d}  FP={int(cm[0][1]):5d}")
    print(f"    FN={int(cm[1][0]):5d}  TP={int(cm[1][1]):5d}")


def _print_pr_tradeoff(rows: list[dict[str, Any]], max_lines: int = 11) -> None:
    if not rows:
        return
    print("  Precision-recall tradeoff (sampled thresholds):")
    print(f"    {'thr':>7} {'Prec':>8} {'Rec':>8} {'F1':>8}")
    step = max(1, len(rows) // max_lines)
    for r in rows[::step]:
        print(
            f"    {r['threshold']:7.3f} {r['precision']:8.4f} {r['recall']:8.4f} {r['f1']:8.4f}"
        )


def _train_random_forest(
    X_train: np.ndarray,
    y_train: np.ndarray,
    tune_hyperparams: bool,
) -> RandomForestClassifier:
    rs_state = int(ML_CONFIG["random_state"])
    if tune_hyperparams:
        search_cfg = ML_CONFIG["rf_search"]
        base = RandomForestClassifier(
            n_estimators=300,
            class_weight="balanced",
            n_jobs=-1,
            random_state=rs_state,
        )
        rs = RandomizedSearchCV(
            base,
            param_distributions=search_cfg["param_distributions"],
            n_iter=int(search_cfg["n_iter"]),
            cv=int(search_cfg["cv"]),
            scoring="f1",
            random_state=rs_state,
            n_jobs=-1,
            refit=True,
        )
        rs.fit(X_train, y_train)
        print(f"  RF search best params: {rs.best_params_}  CV F1={rs.best_score_:.4f}")
        return rs.best_estimator_

    return RandomForestClassifier(
        n_estimators=300,
        max_depth=ML_CONFIG["max_depth"],
        min_samples_split=ML_CONFIG["min_samples_split"],
        min_samples_leaf=ML_CONFIG["min_samples_leaf"],
        class_weight="balanced",
        n_jobs=-1,
        random_state=rs_state,
    ).fit(X_train, y_train)


def _train_logistic_regression(X_train: np.ndarray, y_train: np.ndarray) -> Pipeline:
    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "clf",
                LogisticRegression(
                    max_iter=5000,
                    class_weight="balanced",
                    random_state=int(ML_CONFIG["random_state"]),
                    solver="lbfgs",
                ),
            ),
        ]
    )
    pipe.fit(X_train, y_train)
    return pipe


def _train_decision_tree(X_train: np.ndarray, y_train: np.ndarray) -> DecisionTreeClassifier:
    return DecisionTreeClassifier(
        max_depth=ML_CONFIG.get("max_depth", 18),
        min_samples_split=ML_CONFIG.get("min_samples_split", 8),
        min_samples_leaf=ML_CONFIG.get("min_samples_leaf", 4),
        class_weight="balanced",
        random_state=int(ML_CONFIG["random_state"]),
    ).fit(X_train, y_train)


def _fraud_proba(model: Any, X: np.ndarray) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X)[:, 1]
    decision = getattr(model, "decision_function", None)
    if decision is not None:
        z = decision(X)
        # sigmoid for ROC / thresholding when probabilities missing
        return 1.0 / (1.0 + np.exp(-np.clip(z, -50, 50)))
    raise TypeError("Model must support predict_proba or decision_function")


def train_model(
    data_path: str | None = None,
    n_samples: int | None = None,
    tune_hyperparams: bool = False,
) -> dict[str, Any]:
    """
    Train and compare models; persist the strongest bundle to ``ML_CONFIG['model_filename']``.

    Returns:
        Summary dict: best_model_name, best_threshold, model_path, comparison, per_model details.
    """
    print("=" * 60)
    print("  Credential Fraud Detection - training & comparison")
    print("=" * 60)

    if data_path:
        print(f"\nLoading dataset: {data_path}")
        df = pd.read_csv(data_path)
        df = ensure_credential_ml_columns(df)
    else:
        print("\nGenerating synthetic dataset...")
        df = generate_dataset(n_samples=n_samples or ML_CONFIG["n_samples"])

    data_dir = Path(__file__).resolve().parents[1] / "data"
    data_dir.mkdir(exist_ok=True)
    dataset_path = data_dir / ML_CONFIG["dataset_filename"]
    df.to_csv(dataset_path, index=False)
    print(f"Dataset saved to: {dataset_path}")

    feature_cols = list(ML_CONFIG["features"])
    target_col = ML_CONFIG["target"]
    missing = [c for c in feature_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset missing feature columns: {missing}")

    X = df[feature_cols].to_numpy(dtype=float)
    y = df[target_col].to_numpy(dtype=int)

    print(f"\nFeatures ({len(feature_cols)}): {feature_cols}")
    print(f"Samples: {len(X)}  |  Fraud: {int(y.sum())}  |  Legit: {len(y) - int(y.sum())}")

    strat = y if len(np.unique(y)) > 1 and np.bincount(y).min() >= 2 else None
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=ML_CONFIG["test_size"],
        random_state=int(ML_CONFIG["random_state"]),
        stratify=strat,
    )
    print(f"Train: {len(X_train)}  |  Test: {len(X_test)}")

    trainers: list[tuple[str, str, Callable[[], Any]]] = [
        ("Random Forest", "random_forest", lambda: _train_random_forest(X_train, y_train, tune_hyperparams)),
        ("Logistic Regression", "logistic_regression", lambda: _train_logistic_regression(X_train, y_train)),
        ("Decision Tree", "decision_tree", lambda: _train_decision_tree(X_train, y_train)),
    ]

    per_model: list[dict[str, Any]] = []
    for display_name, key, factory in trainers:
        print(f"\n--- {display_name} ---")
        model = factory()
        y_proba = _fraud_proba(model, X_test)
        best_row, pr_rows = tune_threshold(y_test, y_proba)
        thr = float(best_row["threshold"])
        metrics = evaluate_model(y_test, y_proba, thr)
        print(f"  Best threshold (by F1): {thr}")
        print(
            f"  At threshold - Acc={metrics['accuracy']:.4f}  "
            f"P={metrics['precision']:.4f}  R={metrics['recall']:.4f}  "
            f"F1={metrics['f1_score']:.4f}  ROC-AUC={metrics['roc_auc']:.4f}"
        )
        _print_confusion_matrix(metrics["confusion_matrix"], "Confusion matrix (test)")
        _print_pr_tradeoff(pr_rows)

        entry: dict[str, Any] = {
            "name": display_name,
            "key": key,
            "model": model,
            "operating_threshold": thr,
            "threshold_tuning": best_row,
            "pr_tradeoff": pr_rows,
            "metrics": metrics,
        }
        if key == "random_forest":
            imp = dict(zip(feature_cols, model.feature_importances_))
            entry["feature_importances"] = {k: round(float(v), 6) for k, v in sorted(imp.items(), key=lambda kv: -kv[1])}
            print("  Feature importances (RF):")
            for fname, val in entry["feature_importances"].items():
                bar = "#" * int(min(50, val * 120))
                print(f"    {fname:>22s}: {val:.4f}  {bar}")
        per_model.append(entry)

    print("\n" + "=" * 60)
    print("  Model comparison (metrics at tuned threshold)")
    print("=" * 60)
    print(f"| {'Model':<22} | {'Accuracy':>8} | {'Precision':>9} | {'Recall':>7} | {'F1':>6} | {'ROC-AUC':>8} |")
    print(f"|{'-' * 24}|{'-' * 10}|{'-' * 11}|{'-' * 9}|{'-' * 8}|{'-' * 10}|")
    for m in per_model:
        met = m["metrics"]
        print(
            f"| {m['name']:<22} | {met['accuracy']:8.4f} | {met['precision']:9.4f} | "
            f"{met['recall']:7.4f} | {met['f1_score']:6.4f} | {met['roc_auc']:8.4f} |"
        )

    def rank_key(m: dict[str, Any]) -> tuple[float, float]:
        met = m["metrics"]
        return (float(met["f1_score"]), float(met["roc_auc"]))

    best_entry = max(per_model, key=rank_key)
    print(
        f"\nSelected best: {best_entry['name']} "
        f"(F1={best_entry['metrics']['f1_score']:.4f}, "
        f"ROC-AUC={best_entry['metrics']['roc_auc']:.4f}, "
        f"threshold={best_entry['operating_threshold']:.4f})"
    )

    output_dir = Path(__file__).resolve().parents[1] / "models"
    output_dir.mkdir(exist_ok=True)
    model_path = output_dir / ML_CONFIG["model_filename"]

    bundle = {
        "model": best_entry["model"],
        "model_key": best_entry["key"],
        "model_name": best_entry["name"],
        "operating_threshold": float(best_entry["operating_threshold"]),
        "features": feature_cols,
        "metrics_at_threshold": best_entry["metrics"],
        "comparison": [
            {
                "name": m["name"],
                "key": m["key"],
                "operating_threshold": m["operating_threshold"],
                "metrics": m["metrics"],
            }
            for m in per_model
        ],
    }
    joblib.dump(bundle, model_path)
    print(f"\nBest model bundle saved to: {model_path}")

    return {
        "model_path": str(model_path),
        "best_model_name": best_entry["name"],
        "best_model_key": best_entry["key"],
        "best_threshold": best_entry["operating_threshold"],
        "comparison_table": per_model,
        "saved_bundle_keys": list(bundle.keys()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train credential fraud models with threshold tuning")
    parser.add_argument("--data", type=str, default=None, help="CSV path (otherwise synthetic)")
    parser.add_argument("--samples", type=int, default=None, help="Synthetic row count when --data omitted")
    parser.add_argument(
        "--tune",
        action="store_true",
        help="Run RandomizedSearchCV for Random Forest (max_depth, min_samples_*)",
    )
    args = parser.parse_args()
    train_model(data_path=args.data, n_samples=args.samples, tune_hyperparams=args.tune)

"""
Interactive CLI for fraud-detection experiments.

Run from repository root:
    python ml_model/experiments/main.py

Or from this folder (adds project root to sys.path):
    cd ml_model/experiments
    python main.py
"""

from __future__ import annotations

import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from sklearn.model_selection import train_test_split

# --- ensure imports work when executed as a script ---
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ml_model.experiments import dataset, evaluate, train


def _print_header(title: str) -> None:
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def _prompt_model() -> train.ModelKind:
    print("\n--- Model ---")
    print("1. Random Forest")
    print("2. Logistic Regression")
    print("3. Decision Tree")
    c = input("Choice [1-3]: ").strip()
    if c == "2":
        return "lr"
    if c == "3":
        return "dt"
    return "rf"


def _prompt_training() -> tuple[int, bool]:
    n_raw = input("Number of trees (RF only; e.g. 200) [200]: ").strip() or "200"
    n_est = max(10, int(n_raw))
    bal = input("Use class_weight='balanced'? (y/n) [y]: ").strip().lower() or "y"
    return n_est, bal.startswith("y")


def _prompt_load_or_generate() -> tuple[object, Path | None]:
    """Return (dataframe, csv_path_if_generated)."""
    print("\nLoad existing CSV or generate new?")
    print("1. Generate new dataset (interactive)")
    print("2. Load from CSV path")
    c = input("Choice [1-2]: ").strip()
    if c == "2":
        p = input("Path to CSV: ").strip().strip('"')
        df = dataset.load_dataset_csv(p)
        return df, Path(p)
    cfg = dataset.prompt_dataset_config()
    df, csv_path, _meta = dataset.build_dataset(cfg)
    return df, csv_path


def menu_generate() -> None:
    _print_header("Generate Dataset")
    cfg = dataset.prompt_dataset_config()
    dataset.build_dataset(cfg)


def menu_train() -> None:
    _print_header("Train Model")
    df, _src = _prompt_load_or_generate()
    kind = _prompt_model()
    n_est, balanced = _prompt_training()
    bundle = train.train_on_dataframe(df, kind, n_est, balanced)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = dataset.outputs_dir()
    model_path = out_dir / f"model_{kind}_{stamp}.joblib"
    train.save_model(bundle["model"], model_path)
    rep = evaluate.print_report(
        bundle["model"],
        bundle["X_test"],
        bundle["y_test"],
        bundle["feature_names"],
        train_seconds=bundle["train_seconds"],
    )
    metrics_path = out_dir / f"metrics_{kind}_{stamp}.json"
    evaluate.save_results_json(
        metrics_path,
        {
            "model": kind,
            "model_path": str(model_path),
            "train_seconds": bundle["train_seconds"],
            **rep,
        },
    )


def menu_full_experiment() -> None:
    _print_header("Full Experiment (generate + train + evaluate + save)")
    cfg = dataset.prompt_dataset_config()
    df, csv_path, meta = dataset.build_dataset(cfg)
    kind = _prompt_model()
    n_est, balanced = _prompt_training()
    print("\n[info] Training…")
    bundle = train.train_on_dataframe(df, kind, n_est, balanced)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = dataset.outputs_dir()
    model_path = out_dir / f"model_{kind}_{stamp}.joblib"
    train.save_model(bundle["model"], model_path)
    rep = evaluate.print_report(
        bundle["model"],
        bundle["X_test"],
        bundle["y_test"],
        bundle["feature_names"],
        train_seconds=bundle["train_seconds"],
    )
    metrics_path = out_dir / f"metrics_full_{kind}_{stamp}.json"
    payload = {
        "dataset_csv": str(csv_path),
        "dataset_meta": meta,
        "model": kind,
        "model_path": str(model_path),
        "n_estimators": n_est,
        "class_weight_balanced": balanced,
        "train_seconds": bundle["train_seconds"],
        **rep,
    }
    evaluate.save_results_json(metrics_path, payload)


def menu_compare() -> None:
    _print_header("Compare Models (same train/test split per model)")
    df, _ = _prompt_load_or_generate()
    n_est, balanced = _prompt_training()
    X, y, names = train.feature_matrix(df)
    strat = train._stratify_target(y)
    from ml_model.config import ML_CONFIG

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=ML_CONFIG["test_size"],
        random_state=ML_CONFIG["random_state"],
        stratify=strat,
    )
    rows = []
    for kind in ("rf", "lr", "dt"):
        print(f"\n[info] Training {kind.upper()} …")
        m = train.build_estimator(kind, n_est, balanced)
        t0 = time.perf_counter()
        m.fit(X_train, y_train)
        elapsed = time.perf_counter() - t0
        metrics = evaluate.compute_metrics(m, X_test, y_test)
        rows.append(
            {
                "model": kind.upper(),
                "time_s": round(elapsed, 2),
                **{k: round(v, 4) for k, v in metrics.items()},
            }
        )
        print(f"       done in {elapsed:.2f}s  acc={metrics['accuracy']:.4f}")

    print("\n" + "-" * 72)
    print(f"  {'Model':<6} | {'Acc':>7} | {'Prec':>7} | {'Rec':>7} | {'F1':>7} | {'AUC':>7} | {'s':>6}")
    print("-" * 72)
    best = max(rows, key=lambda r: r["f1_score"])
    for r in rows:
        mark = " *" if r["model"] == best["model"] else ""
        print(
            f"  {r['model']:<6} | {r['accuracy']:>7.4f} | {r['precision']:>7.4f} | "
            f"{r['recall']:>7.4f} | {r['f1_score']:>7.4f} | {r['roc_auc']:>7.4f} | "
            f"{r['time_s']:>6.2f}{mark}"
        )
    print("-" * 72)
    print(f"  Best F1: {best['model']} (highlighted with *)")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = dataset.outputs_dir() / f"compare_{stamp}.json"
    evaluate.save_results_json(out_path, {"runs": rows, "best_f1_model": best["model"]})


def main() -> None:
    while True:
        print("\n" + "#" * 60)
        print("  Fraud Detection - Experiment Runner")
        print("#" * 60)
        print("1. Generate Dataset")
        print("2. Train Model")
        print("3. Run Full Experiment")
        print("4. Compare Models")
        print("5. Exit")
        choice = input("\nSelect option [1-5]: ").strip()
        if choice == "1":
            menu_generate()
        elif choice == "2":
            menu_train()
        elif choice == "3":
            menu_full_experiment()
        elif choice == "4":
            menu_compare()
        elif choice == "5":
            print("Goodbye.")
            break
        else:
            print("Invalid choice.")


if __name__ == "__main__":
    main()

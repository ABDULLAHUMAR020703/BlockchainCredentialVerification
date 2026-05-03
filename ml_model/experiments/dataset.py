"""
Dataset generation prompts and persistence for the experiment CLI.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from ml_model.src.generate_dataset import generate_dataset


def outputs_dir() -> Path:
    path = Path(__file__).resolve().parent / "outputs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def prompt_dataset_config() -> dict[str, Any]:
    """Interactive prompts: fraud preset, size, noise."""
    print("\n--- Dataset type ---")
    print("1. Balanced (85% legit / 15% fraud)")
    print("2. Imbalanced (95% legit / 5% fraud)")
    print("3. Custom fraud %")
    choice = input("Choice [1-3]: ").strip()
    if choice == "2":
        fraud_ratio = 0.05
    elif choice == "3":
        pct = float(input("Fraud percentage (e.g. 10 for 10%): ").strip())
        fraud_ratio = float(np.clip(pct / 100.0, 0.02, 0.35))
    else:
        fraud_ratio = 0.15

    n_raw = input("Dataset size (e.g. 5000, 10000, 50000) [10000]: ").strip() or "10000"
    n_samples = max(500, int(n_raw))

    print("\n--- Noise control ---")
    print("1. Yes (recommended): Gaussian / timeline process noise + label noise (2–5%)")
    print("2. No: cleaner features, no label flips")
    noise_choice = input("Choice [1-2]: ").strip()

    if noise_choice == "2":
        enable_process_noise = False
        label_noise_rate = 0.0
    else:
        enable_process_noise = True
        ln_raw = input("Label noise %% in [2, 5] (default 3): ").strip() or "3"
        try:
            label_noise_rate = float(np.clip(float(ln_raw) / 100.0, 0.02, 0.05))
        except ValueError:
            label_noise_rate = 0.03

    return {
        "n_samples": n_samples,
        "fraud_ratio": fraud_ratio,
        "clamp_fraud_ratio": False,
        "enable_process_noise": enable_process_noise,
        "label_noise_rate": label_noise_rate,
    }


def build_dataset(cfg: dict[str, Any]) -> tuple[Any, Path, dict[str, Any]]:
    """
    Generate DataFrame from config, save CSV + sidecar JSON meta.

    Returns:
        (dataframe, csv_path, meta_dict)
    """
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out = outputs_dir() / f"dataset_{stamp}.csv"
    meta_path = out.with_suffix(".meta.json")

    df = generate_dataset(
        n_samples=cfg["n_samples"],
        fraud_ratio=cfg["fraud_ratio"],
        label_noise_rate=cfg["label_noise_rate"],
        clamp_fraud_ratio=cfg.get("clamp_fraud_ratio", False),
        enable_process_noise=cfg.get("enable_process_noise", True),
    )
    df.to_csv(out, index=False)

    meta = {
        "created_utc": stamp,
        "rows": int(len(df)),
        "fraud_ratio_requested": cfg["fraud_ratio"],
        "label_noise_rate": cfg["label_noise_rate"],
        "process_noise": cfg.get("enable_process_noise", True),
        "csv_path": str(out),
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"\n[OK] Dataset saved: {out}")
    print(f"     Meta saved:    {meta_path}")
    return df, out, meta


def load_dataset_csv(path: str) -> Any:
    import pandas as pd

    return pd.read_csv(path)

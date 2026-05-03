"""
Synthetic dataset generator for academic credential fraud detection.

Generates a large, noisy dataset (50k–100k rows) with overlapping legit/fraud
distributions, borderline fraud, imperfect timelines, and optional label noise
so the learning problem is not trivially separable.

Usage:
    python -m ml_model.src.generate_dataset
    python -m ml_model.src.generate_dataset --samples 100000 --fraud-ratio 0.10
    python -m ml_model.src.generate_dataset --label-noise 0.04 --output ml_model/data/custom.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ml_model.config import ML_CONFIG


LEGITIMATE_INSTITUTIONS = [
    "MIT", "Stanford University", "Harvard University",
    "University of Oxford", "University of Cambridge",
    "ETH Zurich", "National University of Singapore",
    "University of Tokyo", "University of Melbourne",
    "University of Toronto", "IIT Bombay", "IIT Delhi",
    "Peking University", "Seoul National University",
    "Technical University of Munich", "LUMS", "NUST",
    "FAST-NUCES", "COMSATS", "UET Lahore",
    "Punjab University", "Quaid-i-Azam University",
    "Aga Khan University", "GIK Institute", "PIEAS",
]

SUSPICIOUS_INSTITUTIONS = [
    "Global Online Academy", "Universal Degree Mill",
    "Pacific Western University", "Belford University",
    "Almeda University", "Corllins University",
    "Unknown Institute of Technology",
]

# Rare / low-frequency legit names (used for subtle “wrong context” fraud)
RARE_LEGIT_NAMES = [
    "University of the Faroe Islands",
    "University of Greenland",
    "Tokyo College of Music",
    "National Institute of Design Ahmedabad",
]


def generate_dataset(
    n_samples: int | None = None,
    fraud_ratio: float | None = None,
    seed: int | None = None,
    label_noise_rate: float | None = None,
    *,
    clamp_fraud_ratio: bool = True,
    enable_process_noise: bool = True,
) -> pd.DataFrame:
    """
    Build synthetic credential rows with noise, borderline fraud, and label flips.

    Returns columns including derived features and ``is_fraudulent`` (may be
    noisy if ``label_noise_rate`` > 0).

    Args:
        clamp_fraud_ratio: If True, keep fraud ratio in [0.10, 0.15] (default CLI).
            If False (experiment runner), allow roughly [0.02, 0.35].
        enable_process_noise: If False, skip extra Gaussian / timeline slips (cleaner data).
    """
    n_samples = int(n_samples or ML_CONFIG["n_samples"])
    fraud_ratio = float(fraud_ratio if fraud_ratio is not None else ML_CONFIG["fraud_ratio"])
    if clamp_fraud_ratio:
        fraud_ratio = float(np.clip(fraud_ratio, 0.10, 0.15))
    else:
        fraud_ratio = float(np.clip(fraud_ratio, 0.02, 0.35))

    seed = int(seed or ML_CONFIG["random_state"])
    if label_noise_rate is not None:
        lr = float(label_noise_rate)
    else:
        lr = float(ML_CONFIG.get("label_noise_rate", 0.03))
    if lr <= 0:
        label_noise_rate = 0.0
    else:
        label_noise_rate = float(np.clip(lr, 0.02, 0.05))

    rng = np.random.default_rng(seed)
    n_fraud = int(round(n_samples * fraud_ratio))
    n_fraud = min(max(n_fraud, 1), n_samples - 1)
    n_legit = n_samples - n_fraud
    subtle_frac = float(np.clip(ML_CONFIG.get("subtle_fraud_fraction", 0.42), 0.25, 0.55))
    n_subtle = int(round(n_fraud * subtle_frac))
    n_obvious = n_fraud - n_subtle

    print(
        f"Generating {n_samples} samples ({n_legit} legit, {n_fraud} fraud "
        f"= {n_subtle} subtle + {n_obvious} obvious)..."
    )
    print(
        f"  fraud_ratio={fraud_ratio:.3f}, label_noise_rate={label_noise_rate:.3f}, "
        f"process_noise={enable_process_noise}, clamp_fraud={clamp_fraud_ratio}"
    )

    legit = _generate_legitimate(n_legit, rng, process_noise=enable_process_noise)
    fraud_subtle = _generate_subtle_fraud(n_subtle, rng, process_noise=enable_process_noise)
    fraud_obvious = _generate_obvious_fraud(n_obvious, rng)

    df = pd.concat([legit, fraud_subtle, fraud_obvious], ignore_index=True)
    df = df.sample(frac=1, random_state=seed).reset_index(drop=True)

    df = _add_derived_features(df)
    df = _apply_label_noise(df, label_noise_rate, rng)

    print(f"Dataset shape: {df.shape}")
    print(f"Fraud distribution (after label noise):\n{df['is_fraudulent'].value_counts().to_string()}")
    return df


def _generate_legitimate(
    n: int, rng: np.random.Generator, process_noise: bool = True
) -> pd.DataFrame:
    """Legitimate records with optional Gaussian GPA noise and imperfect alignment."""
    institutions = rng.choice(LEGITIMATE_INSTITUTIONS, n).tolist()

    if process_noise:
        gpas = rng.normal(3.15, 0.48, n)
        gpas = gpas + rng.normal(0.0, 0.12, n)
    else:
        gpas = rng.normal(3.15, 0.35, n)
    gpas = np.clip(np.round(gpas, 3), 1.0, 4.0)

    durations = rng.choice([2, 3, 3, 4, 4, 4, 4, 4, 5, 5, 6], n)

    enrollment_years = rng.integers(2004, 2024, n)
    if process_noise:
        slip = rng.integers(-1, 2, n)
    else:
        slip = np.zeros(n, dtype=int)
    graduation_years = enrollment_years + durations + slip

    return pd.DataFrame(
        {
            "student_id": [f"STU-L-{i:06d}" for i in range(n)],
            "institution": institutions,
            "gpa": gpas,
            "degree_duration": durations.astype(int),
            "enrollment_year": enrollment_years,
            "graduation_year": graduation_years.astype(int),
            "is_fraudulent": 0,
        }
    )


def _generate_subtle_fraud(
    n: int, rng: np.random.Generator, process_noise: bool = True
) -> pd.DataFrame:
    """
    Borderline / ambiguous fraud: overlaps legitimate marginal distributions.

    Examples: near-perfect GPA, mild timeline inconsistency, rare-but-real
    institution, duration plausible but year_gap off by one, etc.
    """
    institutions = []
    for _ in range(n):
        r = rng.random()
        if r < 0.55:
            institutions.append(rng.choice(LEGITIMATE_INSTITUTIONS))
        elif r < 0.82:
            institutions.append(rng.choice(RARE_LEGIT_NAMES))
        else:
            institutions.append(rng.choice(SUSPICIOUS_INSTITUTIONS))

    if process_noise:
        gpas = rng.normal(3.78, 0.18, n)
        gpas = gpas + rng.normal(0.0, 0.1, n)
    else:
        gpas = rng.normal(3.78, 0.12, n)
    gpas = np.clip(np.round(gpas, 3), 2.9, 4.0)

    durations = rng.choice([2, 3, 3, 4, 4, 4, 4, 5, 5], n)

    enrollment_years = rng.integers(2006, 2023, n)
    if process_noise:
        mismatch = rng.choice([-1, 0, 1, 2], n, p=[0.2, 0.35, 0.35, 0.1])
    else:
        mismatch = np.zeros(n, dtype=int)
    graduation_years = enrollment_years + durations + mismatch

    return pd.DataFrame(
        {
            "student_id": [f"STU-S-{i:06d}" for i in range(n)],
            "institution": institutions,
            "gpa": gpas,
            "degree_duration": durations.astype(int),
            "enrollment_year": enrollment_years,
            "graduation_year": graduation_years.astype(int),
            "is_fraudulent": 1,
        }
    )


def _generate_obvious_fraud(n: int, rng: np.random.Generator) -> pd.DataFrame:
    """Strong fraud signals (still mixed with a few softer rows for overlap)."""
    institutions = []
    for _ in range(n):
        if rng.random() < 0.45:
            institutions.append(rng.choice(SUSPICIOUS_INSTITUTIONS))
        else:
            institutions.append(rng.choice(LEGITIMATE_INSTITUTIONS))

    gpas = np.where(
        rng.random(n) < 0.28,
        rng.uniform(4.05, 5.2, n),
        np.where(
            rng.random(n) < 0.35,
            np.round(rng.uniform(3.98, 4.0, n), 3),
            np.clip(rng.normal(2.4, 0.6, n) + rng.normal(0, 0.15, n), 1.0, 4.0),
        ),
    )
    gpas = np.round(gpas, 3)

    durations = np.where(
        rng.random(n) < 0.32,
        rng.choice([0, 1, 1], n),
        rng.choice([2, 3, 4, 7, 8, 9, 10], n),
    ).astype(int)

    enrollment_years = rng.integers(1998, 2025, n)
    graduation_years = np.where(
        rng.random(n) < 0.28,
        enrollment_years - rng.integers(1, 6, n),
        np.where(
            rng.random(n) < 0.12,
            enrollment_years + rng.integers(8, 15, n),
            enrollment_years + np.maximum(durations, 1) + rng.integers(-1, 2, n),
        ),
    ).astype(int)

    return pd.DataFrame(
        {
            "student_id": [f"STU-O-{i:06d}" for i in range(n)],
            "institution": institutions,
            "gpa": gpas,
            "degree_duration": durations,
            "enrollment_year": enrollment_years,
            "graduation_year": graduation_years,
            "is_fraudulent": 1,
        }
    )


def _add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """institution_freq, ratios, timeline gaps, and interpretable fraud hints."""
    df = df.copy()
    inst_counts = df["institution"].value_counts()
    df["institution_freq"] = df["institution"].map(inst_counts).astype(int)

    dd = df["degree_duration"].to_numpy(dtype=float)
    gp = df["gpa"].to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(dd > 0, gp / dd, gp * 8.0)
    df["gpa_duration_ratio"] = np.round(np.nan_to_num(ratio, nan=0.0, posinf=50.0), 4).clip(0, 50)

    enr = df["enrollment_year"].astype(int)
    grad = df["graduation_year"].astype(int)
    dur = df["degree_duration"].astype(int)
    df["year_gap"] = grad - enr - dur
    actual_span = (grad - enr).astype(int)
    df["duration_anomaly"] = (dur - actual_span).abs().astype(int)
    df["is_high_gpa"] = (gp > 3.7).astype(int)
    df["is_fast_track"] = (dur < 3).astype(int)
    return df


def ensure_credential_ml_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Ensure engineered columns match ML training expectations.

    Recomputes derived fields when loading older CSVs (e.g. missing new flags).
    If ``institution`` is present, uses full ``_add_derived_features``; otherwise
    fills ``institution_freq`` and derived numerics from existing timeline/GPA.
    """
    required = {"gpa", "degree_duration", "enrollment_year", "graduation_year", "is_fraudulent"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Dataset missing required columns: {sorted(missing)}")
    if "institution" in df.columns:
        return _add_derived_features(df)
    df = df.copy()
    if "institution_freq" not in df.columns:
        df["institution_freq"] = 1
    dd = df["degree_duration"].to_numpy(dtype=float)
    gp = df["gpa"].to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(dd > 0, gp / dd, gp * 8.0)
    df["gpa_duration_ratio"] = np.round(np.nan_to_num(ratio, nan=0.0, posinf=50.0), 4).clip(0, 50)
    enr = df["enrollment_year"].astype(int)
    grad = df["graduation_year"].astype(int)
    dur = df["degree_duration"].astype(int)
    df["year_gap"] = (grad - enr - dur).astype(int)
    actual_span = (grad - enr).astype(int)
    df["duration_anomaly"] = (dur - actual_span).abs().astype(int)
    df["is_high_gpa"] = (gp > 3.7).astype(int)
    df["is_fast_track"] = (dur < 3).astype(int)
    return df


def _apply_label_noise(df: pd.DataFrame, rate: float, rng: np.random.Generator) -> pd.DataFrame:
    """Randomly flip a fraction of labels to simulate mis-labelling / audit noise."""
    df = df.copy()
    if rate <= 0:
        return df
    n = len(df)
    n_flip = int(round(n * rate))
    n_flip = min(max(n_flip, 0), n)
    if n_flip <= 0:
        return df
    idx = rng.choice(n, size=n_flip, replace=False)
    df.loc[idx, "is_fraudulent"] = 1 - df.loc[idx, "is_fraudulent"].astype(int)
    return df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate synthetic credential dataset")
    parser.add_argument(
        "--samples",
        type=int,
        default=ML_CONFIG["n_samples"],
        help="Total rows (recommended 50_000–100_000)",
    )
    parser.add_argument(
        "--fraud-ratio",
        type=float,
        default=ML_CONFIG["fraud_ratio"],
        help="Target fraud fraction (clamped to [0.10, 0.15])",
    )
    parser.add_argument(
        "--label-noise",
        type=float,
        default=ML_CONFIG.get("label_noise_rate", 0.03),
        help="Fraction of labels randomly flipped (clamped to [0.02, 0.05])",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output CSV path (default: ml_model/data/synthetic_credentials.csv)",
    )
    args = parser.parse_args()

    dataset = generate_dataset(
        n_samples=args.samples,
        fraud_ratio=args.fraud_ratio,
        label_noise_rate=args.label_noise,
    )

    output_path = args.output or str(
        Path(__file__).resolve().parents[1] / "data" / ML_CONFIG["dataset_filename"]
    )
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(output_path, index=False)
    print(f"\nDataset saved to: {output_path}")

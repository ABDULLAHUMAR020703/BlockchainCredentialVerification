"""
Data preprocessing pipeline for credential fraud detection.
"""

import pandas as pd
import numpy as np
from sklearn.preprocessing import LabelEncoder, StandardScaler


def load_dataset(filepath: str) -> pd.DataFrame:
    """Load raw credential data from CSV."""
    return pd.read_csv(filepath)


def preprocess(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """
    Clean and encode the dataset.

    Returns:
        X: feature matrix
        y: target vector
    """
    df = df.copy()

    # Handle missing values
    df["description"] = df["description"].fillna("")
    df["title_length"] = df["title"].str.len()
    df["description_length"] = df["description"].str.len()

    # Encode categorical columns
    le = LabelEncoder()
    df["credential_type_encoded"] = le.fit_transform(df["credential_type"])

    # Boolean flags → int
    df["has_ipfs_hash"] = df["ipfs_hash"].notna().astype(int)
    df["has_tx_hash"] = df["tx_hash"].notna().astype(int)
    df["is_degree"] = (df["credential_type"] == "degree").astype(int)

    feature_cols = [
        "title_length",
        "description_length",
        "is_degree",
        "has_ipfs_hash",
        "has_tx_hash",
        "issuer_reputation_score",
        "days_since_issue",
        "credential_type_encoded",
    ]

    X = df[feature_cols].values
    y = df["is_fraudulent"].values

    # Scale features
    scaler = StandardScaler()
    X = scaler.fit_transform(X)

    return X, y


def generate_synthetic_data(n_samples: int = 1000) -> pd.DataFrame:
    """Generate synthetic training data for development and testing."""
    rng = np.random.default_rng(42)

    types = ["degree", "certificate", "diploma", "license", "badge"]
    data = {
        "title": [f"Credential_{i}" for i in range(n_samples)],
        "description": [f"Description for credential {i}" if rng.random() > 0.1 else "" for i in range(n_samples)],
        "credential_type": rng.choice(types, n_samples).tolist(),
        "ipfs_hash": ["Qm" + "a" * 44 if rng.random() > 0.15 else None for _ in range(n_samples)],
        "tx_hash": ["0x" + "b" * 64 if rng.random() > 0.1 else None for _ in range(n_samples)],
        "issuer_reputation_score": rng.uniform(0, 1, n_samples),
        "days_since_issue": rng.integers(1, 3650, n_samples),
        "is_fraudulent": rng.choice([0, 1], n_samples, p=[0.85, 0.15]).tolist(),
    }
    return pd.DataFrame(data)

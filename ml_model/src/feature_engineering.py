"""
Feature engineering utilities for the credential fraud model.
"""

import numpy as np
import pandas as pd


def compute_issuer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate issuer-level statistics as features."""
    issuer_stats = df.groupby("issuer_id").agg(
        total_issued=("id", "count"),
        revoked_count=("status", lambda x: (x == "revoked").sum()),
        avg_title_length=("title", lambda x: x.str.len().mean()),
    ).reset_index()

    issuer_stats["revocation_rate"] = issuer_stats["revoked_count"] / issuer_stats["total_issued"]
    return issuer_stats


def time_based_features(df: pd.DataFrame) -> pd.DataFrame:
    """Extract time-based features from timestamps."""
    df = df.copy()
    df["created_at"] = pd.to_datetime(df["created_at"])
    df["hour_of_day"] = df["created_at"].dt.hour
    df["day_of_week"] = df["created_at"].dt.dayofweek
    df["is_weekend"] = df["day_of_week"].isin([5, 6]).astype(int)
    return df


def text_features(df: pd.DataFrame) -> pd.DataFrame:
    """Extract simple text-based features."""
    df = df.copy()
    df["title_word_count"] = df["title"].str.split().str.len()
    df["desc_word_count"] = df["description"].fillna("").str.split().str.len()
    df["has_special_chars"] = df["title"].str.contains(r"[^a-zA-Z0-9\s]", regex=True).astype(int)
    return df

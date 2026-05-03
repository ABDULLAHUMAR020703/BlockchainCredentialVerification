"""
ML module configuration for academic credential fraud detection.
"""

ML_CONFIG = {
    # -- Model hyperparameters (Random Forest; tune for precision on noisy data) --
    "model_type": "RandomForestClassifier",
    "n_estimators": 300,
    "max_depth": 18,
    "min_samples_split": 8,
    "min_samples_leaf": 4,
    "test_size": 0.2,
    "random_state": 42,

    # -- Feature columns (must match generate_dataset / predict_fraud) --
    # Note: is_recent_grad removed (weak on noisy data); added interpretable flags.
    "features": [
        "gpa",
        "degree_duration",
        "enrollment_year",
        "graduation_year",
        "institution_freq",
        "gpa_duration_ratio",
        "year_gap",
        "is_high_gpa",
        "is_fast_track",
        "duration_anomaly",
    ],

    "target": "is_fraudulent",

    # -- Paths --
    "model_filename": "credential_scorer.joblib",
    "dataset_filename": "synthetic_credentials.csv",

    # -- Synthetic data generation --
    # Target 50k–100k range; default 75k. Fraud 10–15% of rows (default 12%).
    "n_samples": 75_000,
    "fraud_ratio": 0.12,
    # Randomly flip this fraction of labels after generation (2–5%; default 3%).
    "label_noise_rate": 0.03,
    # Share of *fraud* rows that are subtle / borderline (rest are obvious).
    "subtle_fraud_fraction": 0.42,
    # Probability threshold search on held-out set (inclusive endpoints).
    "threshold_tuning": {"low": 0.5, "high": 0.9, "num_steps": 41},
    # Optional RF hyperparameter search (used when training with --tune).
    "rf_search": {
        "n_iter": 18,
        "cv": 3,
        "param_distributions": {
            "max_depth": [12, 16, 18, 20, 24, 28, 32, None],
            "min_samples_split": [4, 6, 8, 10, 12, 16],
            "min_samples_leaf": [2, 3, 4, 6, 8],
        },
    },
}

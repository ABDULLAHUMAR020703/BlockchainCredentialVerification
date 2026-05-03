"""
Centralised application configuration loaded from environment variables.
"""

from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_data_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App
    APP_ENV: str = "development"
    APP_PORT: int = 8000
    APP_HOST: str = "0.0.0.0"
    SECRET_KEY: str = "change-me"
    DEBUG: bool = True

    # JSON persistence (credentials + users)
    JSON_DATA_DIR: Path = Field(default_factory=_default_data_dir)

    # Blockchain
    RPC_URL: str = "http://127.0.0.1:8545"
    CONTRACT_ADDRESS: str = ""
    DEPLOYER_PRIVATE_KEY: str = ""
    CHAIN_ID: int = 31337

    # IPFS
    IPFS_PROVIDER: str = "mock"
    PINATA_API_KEY: str = ""
    PINATA_SECRET_API_KEY: str = ""
    PINATA_GATEWAY_URL: str = "https://gateway.pinata.cloud/ipfs/"

    # ML
    ML_MODEL_PATH: str = "./ml_model/models/credential_scorer.joblib"
    # Risk bands for issuance: [0, safe) = Safe, [safe, high) = Suspicious, [high, 1] = High Risk
    ML_SAFE_THRESHOLD: float = 0.3
    ML_HIGH_RISK_THRESHOLD: float = 0.7
    # When fraud score is in the High Risk band: reject (403) or still issue with status "flagged"
    # Accepts: reject | flag (case-insensitive; strips quotes/spaces from .env)
    ML_HIGH_RISK_MODE: str = "reject"
    # Deprecated: kept for .env compatibility; issuance uses ML_HIGH_RISK_THRESHOLD + ML_HIGH_RISK_MODE
    ML_CONFIDENCE_THRESHOLD: float = 0.75

    @field_validator("ML_HIGH_RISK_MODE", mode="before")
    @classmethod
    def _normalize_ml_high_risk_mode(cls, v):
        if v is None:
            return "reject"
        s = str(v).strip().strip('"').strip("'").lower()
        if s in ("flag", "allow", "warn", "issue_flagged", "issue"):
            return "flag"
        return "reject"

    @model_validator(mode="after")
    def _validate_ml_thresholds(self):
        if not (0.0 < self.ML_SAFE_THRESHOLD < self.ML_HIGH_RISK_THRESHOLD < 1.0):
            raise ValueError(
                "ML thresholds must satisfy 0 < ML_SAFE_THRESHOLD < ML_HIGH_RISK_THRESHOLD < 1"
            )
        return self

    # JWT
    JWT_SECRET: str = "change-me"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 60


settings = Settings()

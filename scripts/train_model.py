"""
train_model.py
Convenience wrapper to train the ML model from the project root.
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ml_model.src.train import train


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Train the credential fraud model")
    parser.add_argument("--data", type=str, default=None, help="Path to training CSV")
    args = parser.parse_args()
    train(data_path=args.data)

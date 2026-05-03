"""
Federated Learning Simulation for Academic Credential Fraud Detection.

This script simulates a Federated Learning (FL) environment where multiple
institutions collaborate to build a robust fraud detection system WITHOUT
sharing their raw student data.

Flow:
1. Data Distribution: A global dataset is split among N institutions.
2. Local Training: Each institution trains a local Random Forest model
   using only its private data.
3. Inference/Aggregation: To evaluate a new credential, all local models
   provide a risk score (probability). The central server averages these
   scores to make a final, aggregated prediction.

Note: This is a simulated ensemble approach (Soft Voting) demonstrating
the privacy-preserving concept of FL, rather than a distributed system.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.model_selection import train_test_split

# Import the existing dataset generator and config
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ml_model.config import ML_CONFIG
from ml_model.src.generate_dataset import generate_dataset


class InstitutionNode:
    """Simulates a single university participating in the federated network."""
    
    def __init__(self, name: str):
        self.name = name
        self.local_model = RandomForestClassifier(
            n_estimators=50,  # Smaller local forests
            max_depth=10,
            random_state=ML_CONFIG["random_state"],
            class_weight="balanced"
        )
        self.local_data_X = None
        self.local_data_y = None
        self.is_trained = False

    def receive_data(self, X: np.ndarray, y: np.ndarray):
        """Receive private local data (not shared with others)."""
        self.local_data_X = X
        self.local_data_y = y
        print(f"[{self.name}] Received {len(X)} private records.")

    def train_local_model(self):
        """Train the model strictly on local data."""
        if self.local_data_X is None:
            raise ValueError(f"[{self.name}] No data to train on!")
            
        print(f"[{self.name}] Training local model...")
        self.local_model.fit(self.local_data_X, self.local_data_y)
        self.is_trained = True
        print(f"[{self.name}] Training complete.")

    def predict_proba_local(self, X: np.ndarray) -> np.ndarray:
        """Output only the prediction probabilities (no raw data shared)."""
        if not self.is_trained:
            raise ValueError(f"[{self.name}] Model is not trained!")
        return self.local_model.predict_proba(X)[:, 1]


class FederatedServer:
    """Central server that aggregates outputs from local institution models."""
    
    def __init__(self, institutions: list[InstitutionNode]):
        self.institutions = institutions

    def aggregate_predictions(self, X_test: np.ndarray) -> np.ndarray:
        """
        Federated Inference: 
        Collects prediction probabilities from all participating institutions
        and averages them to form a final global prediction.
        """
        print("\n[Federated Server] Requesting predictions from all institutions...")
        
        all_probas = []
        for inst in self.institutions:
            # Each institution shares ONLY its model's output scores
            local_proba = inst.predict_proba_local(X_test)
            all_probas.append(local_proba)
            
        # Aggregate: Average the probabilities (Soft Voting)
        all_probas = np.array(all_probas)
        global_proba = np.mean(all_probas, axis=0)
        
        print("[Federated Server] Successfully aggregated predictions.")
        return global_proba


def simulate_federated_learning():
    """Run the federated learning simulation loop."""
    print("============================================================")
    print("  Federated Learning Simulation: Fraud Detection")
    print("============================================================\n")

    # 1. Generate Global Dataset
    print("Step 1: Generating global dataset...")
    df = generate_dataset(n_samples=6000, fraud_ratio=0.15)
    
    # Feature columns
    feature_cols = ML_CONFIG["features"]
    target_col = ML_CONFIG["target"]
    X = df[feature_cols].values
    y = df[target_col].values

    # Hold out a global test set to evaluate the federated system
    X_train_global, X_test, y_train_global, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # 2. Distribute data to institutions
    print("\nStep 2: Distributing data to 4 institutions...")
    institution_names = ["MIT", "Stanford", "Oxford", "NUST"]
    institutions = [InstitutionNode(name) for name in institution_names]
    
    # Split the training data into 4 equal chunks
    chunk_size = len(X_train_global) // len(institutions)
    
    for i, inst in enumerate(institutions):
        start_idx = i * chunk_size
        end_idx = start_idx + chunk_size
        
        # Simulate local, private datasets
        X_local = X_train_global[start_idx:end_idx]
        y_local = y_train_global[start_idx:end_idx]
        inst.receive_data(X_local, y_local)

    # 3. Local Training Loop
    print("\nStep 3: Initiating Local Training Loop...")
    for inst in institutions:
        inst.train_local_model()

    # 4. Federated Aggregation & Evaluation
    print("\nStep 4: Federated Evaluation on Global Test Set...")
    server = FederatedServer(institutions)
    
    # Get aggregated probabilities
    global_probas = server.aggregate_predictions(X_test)
    
    # Threshold at 0.5 for final binary classification
    global_preds = (global_probas >= 0.5).astype(int)

    # Calculate Metrics
    acc = accuracy_score(y_test, global_preds)
    prec = precision_score(y_test, global_preds)
    rec = recall_score(y_test, global_preds)
    f1 = f1_score(y_test, global_preds)

    print("\n============================================================")
    print("  Federated Model Global Performance")
    print("============================================================")
    print(f"  Accuracy:  {acc:.4f}")
    print(f"  Precision: {prec:.4f}")
    print(f"  Recall:    {rec:.4f}")
    print(f"  F1-Score:  {f1:.4f}")
    print("============================================================")


if __name__ == "__main__":
    simulate_federated_learning()

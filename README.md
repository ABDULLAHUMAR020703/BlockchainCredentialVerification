# TrustBlock: AI-Enhanced Blockchain Credential Verification System

![TrustBlock](https://img.shields.io/badge/Status-Active-success) ![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688) ![React](https://img.shields.io/badge/Frontend-React-61dafb) ![Solidity](https://img.shields.io/badge/Blockchain-Solidity-363636) ![Machine Learning](https://img.shields.io/badge/AI-Scikit--learn-f7931e)

## 📖 Overview

TrustBlock is a prototype system designed to issue, store, and verify academic and professional credentials securely (research / coursework demo). 

**The Problem:** The proliferation of "diploma mills" and forged academic certificates makes it difficult for employers to verify an applicant's true qualifications. Traditional verification is slow, manual, and prone to human error.

**The Solution:** TrustBlock combines on-chain commitments (Solidity / Web3.py) with ML-driven risk scoring and explainable reasons. Metadata and users are stored in **JSON files** under `data/` (easy demos; no database server). Credentials are bound to IPFS payloads and a registry hash on-chain; the API issues, verifies, revokes, and records an **audit trail** for transparency.

---

## ✨ Features

- **🛡️ Blockchain Verification:** Immutable, decentralized verification using smart contracts. Credentials cannot be altered or faked once issued.
- **🧠 AI Fraud Detection:** A Random Forest model scores each issuance before any blockchain write (`ml_model` / `ml_service.py`). **Risk bands** (not a single reject threshold) drive issuance: **Safe** → issued as `verified`; **Suspicious** → issued as `flagged`; **High Risk** → rejected by default or issued as `flagged` when `ML_HIGH_RISK_MODE=flag`. Thresholds are set via **`ML_SAFE_THRESHOLD`** and **`ML_HIGH_RISK_THRESHOLD`**. **Explainability** (`ai_service.py`) adds `fraud_score`, banded **`risk_level`**, **`reasons`** (rules + model flags + optional SHAP), and **`ml_explanation`** on the issue response.
- **📦 IPFS Decentralized Storage:** Credential metadata and files are pinned to IPFS (via Pinata when configured). Local development can use in-memory mock storage via `IPFS_PROVIDER=mock`.
- **🔐 Role-Based Access Control:** JWT **Bearer** auth with roles: **`issuer`** (issue + revoke), **`verifier`** (structured verify + audit log read), and **`holder`** (default for registered users).
- **📋 Audit trail:** Append-only **`audit_logs.json`** under the data directory (`audit_service.py`). Issuance (success / high-risk reject), verifier runs, and revokes are logged. **`GET /api/v1/logs`** returns the log (issuer or verifier).
- **💅 Premium UI:** A sleek, glassmorphism-inspired React frontend for seamless credential uploading and verification.

---

## 🔄 Data Flow

When a credential is issued, data is split across lightweight JSON files and chain/IPFS (no PostgreSQL or SQLAlchemy):

1. **JSON store (`data/credentials.json`):** Core metadata — `ipfs_hash`, `tx_hash`, `ml_risk_score`, `on_chain_hash`, `status` (`verified` | `flagged` | `revoked`), issuer/holder fields, timestamps. Written via **`storage_service.py`** with file locking and atomic writes.
2. **Users (`data/users.json`):** Registration and JWT lookup (`user_storage_service.py`), same locking pattern.
3. **Audit (`data/audit_logs.json`):** Append-only events for issuance, verification, revocation, and fraud signals (`audit_service.py`).
4. **IPFS:** Credential JSON is pinned via **`ipfs_storage_service.py`** (Pinata or **`IPFS_PROVIDER=mock`** in-memory for local dev).
5. **Blockchain:** The keccak **bytes32** commitment is registered on-chain; the JSON file stores the tx hash and commitment hex for lookup and revoke.

---

## 🛠️ Tech Stack

*   **Backend:** Python 3, FastAPI, Pydantic, **file-based JSON** persistence (`filelock` for safe concurrent access)
*   **Machine Learning:** Scikit-learn, Pandas, NumPy, Joblib; optional **SHAP** for tree-model explanations (`pip install "shap>=0.44"`)
*   **Blockchain:** Solidity, Hardhat, Web3.py
*   **Persistence:** `data/credentials.json`, `data/users.json`, `data/audit_logs.json` (path override: **`JSON_DATA_DIR`**)
*   **Decentralized file storage:** IPFS via Pinata API or mock provider
*   **Frontend:** React (Create React App), Axios

---

## 🚀 Setup Instructions

### 1. Blockchain Setup

First, spin up your local Ethereum node and deploy the smart contract.

> **Network Clarification:**
> *   **Local Development:** Uses the local Hardhat network.
> *   **Other networks:** Point `RPC_URL` and `CONTRACT_ADDRESS` at your target chain after deployment.
> *   **Backend:** The API uses `Web3.py` with `RPC_URL`, `CONTRACT_ADDRESS`, and `DEPLOYER_PRIVATE_KEY` from `.env` (node must be running for write operations).

```bash
cd blockchain
npm install
# Start local Hardhat node
npx hardhat node
# In a separate terminal, deploy the contract
npx hardhat run scripts/deploy.js --network localhost
```
*Take note of the deployed Contract Address.*

### 2. Machine Learning Setup

Generate the synthetic dataset and train the fraud detection model.

```bash
cd ml_model
pip install -r requirements.txt
# Generate 5,000 synthetic credentials
python -m src.generate_dataset
# Train the Random Forest model and save it as a .joblib file
python -m src.train
```

### 3. Backend Setup

Configure the FastAPI server.

Python dependencies live in the **repository root** (`requirements.txt`). Install them from the repo root, or reference that file from `backend`:

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Or `venv\Scripts\activate` on Windows
pip install -r ../requirements.txt
```

#### Environment Variables
Create a `.env` file inside **`backend/`** (same folder you run `uvicorn` from). You can start from the repo’s `.env.example` and adjust paths.

```env
APP_ENV=development

# Optional: directory for credentials.json, users.json, audit_logs.json (default: backend/data)
# JSON_DATA_DIR=/absolute/or/relative/path

# Blockchain
RPC_URL=http://127.0.0.1:8545
CHAIN_ID=31337
CONTRACT_ADDRESS=<your_deployed_contract_address>
DEPLOYER_PRIVATE_KEY=<hex_private_key_do_not_commit_real_keys>

# IPFS
IPFS_PROVIDER=mock   # use pinata + keys when pinning for real
PINATA_API_KEY=<your_pinata_key>
PINATA_SECRET_API_KEY=<your_pinata_secret>

# AI — risk bands for issuance (scores are 0–1 fraud probability)
ML_MODEL_PATH=../ml_model/models/credential_scorer.joblib
ML_SAFE_THRESHOLD=0.3
ML_HIGH_RISK_THRESHOLD=0.7
ML_HIGH_RISK_MODE=reject   # reject | flag  (flag = still issue on-chain with status "flagged")

JWT_SECRET=<generate_a_strong_secret>
JWT_ALGORITHM=HS256
JWT_EXPIRATION_MINUTES=60
```

> **⚠️ Security:** Never commit real private keys or production secrets. Replace placeholders locally.

Start the backend **from the `backend` directory**:

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

### 4. Frontend Setup

The frontend uses **Create React App** (`react-scripts`), not Vite.

```bash
cd frontend
npm install
npm run dev
```

By default CRA serves at **`http://localhost:3000`** (not port 5173). The bundled UI includes **Login** (`/login`), **Issue credential** (`/issue`, Axios + JWT from `localStorage`), and **On-chain verify** (`/verify`, calls `GET /api/v1/credentials/{id}`). Override the API base with **`REACT_APP_API_BASE_URL`** (default `http://localhost:8000/api/v1`) if the backend is not on localhost.

---

## 💻 Usage & API Examples

Interactive docs: `http://localhost:8000/docs`

Registered API prefixes:

| Prefix | Purpose |
|--------|---------|
| `/api/v1/users` | Register, login (OAuth2 password form), JWT |
| `/api/v1/credentials` | Issue, list, chain verification by id, revoke |
| `/api/v1/verify` | Composite verification (verifier role) |
| `/api/v1/storage` | IPFS / upload helpers |
| `/api/v1/logs` | Append-only audit log JSON (**issuer** or **verifier** JWT) |

### Log in (POST `/api/v1/users/login`)

OAuth2 password flow: `username` = email, `password` = password. Returns `access_token` (JWT).

```bash
curl -X POST http://localhost:8000/api/v1/users/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=you@example.com&password=yourpassword"
```

### Issue a credential (POST `/api/v1/credentials`)

**Requires** header `Authorization: Bearer <token>` and user role **`issuer`**. Runs ML scoring → IPFS upload → on-chain `issueCredential` → append row to **`data/credentials.json`** and a **`credential_issued`** audit entry.

```bash
curl -X POST http://localhost:8000/api/v1/credentials \
  -H "Authorization: Bearer <issuer_jwt>" \
  -H "Content-Type: application/json" \
  -d '{
    "holder_address": "0x1234567890123456789012345678901234567890",
    "credential_type": "degree",
    "title": "BSc Computer Science",
    "description": "Four year undergraduate programme",
    "gpa": 3.8,
    "degree_duration": 4,
    "enrollment_year": 2018,
    "graduation_year": 2022,
    "institution_freq": 150
  }'
```

**Success (201):** returns `CredentialResponse` with `ipfs_hash`, `on_chain_hash`, `tx_hash`, `ml_risk_score`, `status` (`verified` or `flagged`), and **`ml_explanation`**: `fraud_score`, `risk_level` (Safe, Suspicious, or High Risk), matching `status`, `reasons`, and `shap_used`.

**High risk rejected (403 JSON):** e.g. `{ "error": "...", "fraud_score", "risk_level": "High Risk", "status": "rejected", "reasons": [...] }` when `ML_HIGH_RISK_MODE=reject`.

### Chain verification (GET `/api/v1/credentials/{id}`)

**No JWT required.** Verification does **not** trust stored JSON for on-chain validity beyond lookup:

1. Load the row and IPFS CID.
2. Download the same JSON from storage as at issuance.
3. Recompute the keccak **bytes32** commitment (canonical JSON + `ipfs_hash`).
4. Call the smart contract `verifyCredential(bytes32)` with that hash.

**Response:**

```json
{
  "is_valid": true,
  "on_chain_status": "valid"
}
```

`on_chain_status` is `"valid"` only if the contract reports the credential active; otherwise `"revoked"` (includes revoked on-chain or hash not valid).

### Structured verify (GET `/api/v1/verify/{credential_id}`)

**Requires** `Authorization: Bearer <token>` with role **`verifier`**. Combines on-chain status, commitment checks vs stored hash, and ML scoring into a `VerificationResult` (see `/docs` schema). Writes **`credential_verified`** (and **`fraud_detected`** when appropriate) to **`audit_logs.json`**.

### Revoke (POST `/api/v1/credentials/{id}/revoke`)

**Requires** `Authorization: Bearer <token>` and role **`issuer`**. Submits `revokeCredential` on-chain and updates **`status`** to `revoked` in JSON storage. Appends **`credential_revoked`** to the audit log.

```bash
curl -X POST http://localhost:8000/api/v1/credentials/1/revoke \
  -H "Authorization: Bearer <issuer_jwt>"
```

**Response:** `{ "message": "Credential revoked", "id": 1, "revoke_tx_hash": "0x..." }`

### List credentials (GET `/api/v1/credentials`)

Public list with optional `skip` / `limit` query params.

### Audit log (GET `/api/v1/logs`)

**Requires** JWT with role **`issuer`** or **`verifier`**. Returns the full array from **`audit_logs.json`** (oldest entries first).

---

## 🧪 Tests

From the **repository root**, install deps (see Backend Setup) and run:

```bash
python -m pytest
```

`pytest.ini` disables a broken optional Web3 pytest plugin so the suite starts cleanly.

---

## 📜 License
This project is licensed under the MIT License.

"""
seed_data.py
Populate the backend database with sample users and credentials for development.
"""

import requests

API_BASE = "http://localhost:8000/api/v1"

SAMPLE_USERS = [
    {"wallet_address": "0x" + "A" * 40, "name": "University of Tech", "email": "admin@unioftech.edu", "password": "SecurePass1!", "role": "issuer"},
    {"wallet_address": "0x" + "B" * 40, "name": "Alice Holder", "email": "alice@example.com", "password": "SecurePass2!", "role": "holder"},
    {"wallet_address": "0x" + "C" * 40, "name": "Accreditation Board", "email": "verify@board.org", "password": "SecurePass3!", "role": "verifier"},
]

SAMPLE_CREDENTIALS = [
    {"holder_address": "0x" + "B" * 40, "credential_type": "degree", "title": "BSc Computer Science", "description": "4-year undergraduate programme"},
    {"holder_address": "0x" + "B" * 40, "credential_type": "certificate", "title": "AWS Solutions Architect", "description": "Professional cloud certification"},
    {"holder_address": "0x" + "B" * 40, "credential_type": "diploma", "title": "Data Science Bootcamp", "description": "6-month intensive programme"},
]


def seed():
    print("🌱 Seeding users …")
    for user in SAMPLE_USERS:
        resp = requests.post(f"{API_BASE}/users/register", json=user)
        print(f"  {user['name']}: {resp.status_code}")

    print("\n🌱 Seeding credentials …")
    for cred in SAMPLE_CREDENTIALS:
        resp = requests.post(f"{API_BASE}/credentials/", json=cred)
        print(f"  {cred['title']}: {resp.status_code}")

    print("\n✅ Seeding complete.")


if __name__ == "__main__":
    seed()

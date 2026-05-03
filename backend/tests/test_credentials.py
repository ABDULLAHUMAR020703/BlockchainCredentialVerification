"""
Test suite for credential endpoints.
"""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.deps.auth import get_current_user
from app.main import app

client = TestClient(app)


class _FakeIssuer:
    id = 1
    role = "issuer"


@pytest.fixture
def override_issuer():
    app.dependency_overrides[get_current_user] = lambda: _FakeIssuer()
    yield
    app.dependency_overrides.clear()


def test_health_check():
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


@patch("app.routes.credentials.BlockchainService")
def test_issue_credential(mock_bc_class, override_issuer):
    """Issuance requires a live chain; stub the signing layer for CI/local tests."""
    mock_inst = MagicMock()
    mock_inst.issue_credential.return_value = "0x" + "aa" * 32
    mock_bc_class.return_value = mock_inst

    payload = {
        "holder_address": "0x" + "a" * 40,
        "credential_type": "degree",
        "title": "BSc Computer Science",
        "description": "Undergraduate degree",
        "gpa": 3.5,
        "degree_duration": 4,
        "enrollment_year": 2018,
        "graduation_year": 2022,
        "institution_freq": 150,
    }
    resp = client.post("/api/v1/credentials", json=payload)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] in ("verified", "flagged")
    assert body.get("on_chain_hash")
    assert "ml_explanation" in body
    expl = body["ml_explanation"]
    assert "fraud_score" in expl and "risk_level" in expl and "reasons" in expl
    assert expl["risk_level"] in ("Safe", "Suspicious", "High Risk")
    assert expl.get("status") == body.get("status")
    assert body["status"] in ("verified", "flagged")
    assert isinstance(expl["reasons"], list)
    mock_inst.issue_credential.assert_called_once()


def test_list_credentials():
    resp = client.get("/api/v1/credentials/")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

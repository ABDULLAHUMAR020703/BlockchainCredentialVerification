import React, { useState } from "react";
import Layout from "../components/Layout";
import { verifyCredentialById } from "../api/client";

export default function VerifyPage() {
  const [credentialId, setCredentialId] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setResult(null);
    const id = parseInt(credentialId, 10);
    if (Number.isNaN(id) || id < 1) {
      setError("Enter a positive integer credential ID.");
      return;
    }
    setLoading(true);
    try {
      const data = await verifyCredentialById(id);
      setResult(data);
    } catch (err) {
      const msg =
        err.response?.data?.detail ||
        err.response?.data?.message ||
        err.message ||
        "Verification failed";
      setError(typeof msg === "string" ? msg : JSON.stringify(msg));
    } finally {
      setLoading(false);
    }
  };

  const valid = result?.is_valid === true;
  const revoked = result && result.is_valid !== true;

  return (
    <Layout title="Verify credential (on-chain)">
      <p style={{ color: "#555", marginBottom: "16px", fontSize: "0.95rem" }}>
        Calls <code>GET /api/v1/credentials/{"{id}"}</code> — no login required. Compares IPFS
        payload to the registry commitment.
      </p>
      <form onSubmit={handleSubmit} style={card}>
        <label style={labelStyle}>Credential ID</label>
        <input
          type="number"
          min={1}
          value={credentialId}
          onChange={(e) => setCredentialId(e.target.value)}
          placeholder="e.g. 1"
          style={inputStyle}
        />
        {error && <p style={{ color: "#b91c1c", marginTop: "10px", fontSize: "0.9rem" }}>{error}</p>}
        <button type="submit" disabled={loading} style={btnPrimary}>
          {loading ? "Checking…" : "Verify"}
        </button>
      </form>

      {result && (
        <div style={{ ...card, marginTop: "20px" }}>
          <h2 style={{ fontSize: "1.05rem", marginBottom: "12px" }}>Result</h2>
          <p style={{ marginBottom: "8px" }}>
            <strong>Valid on-chain (binding + registry):</strong>{" "}
            <span style={{ color: valid ? "#15803d" : "#b91c1c" }}>
              {valid ? "Yes" : "No"}
            </span>
          </p>
          <p>
            <strong>Registry status:</strong>{" "}
            <span
              style={{
                color: result.on_chain_status === "valid" ? "#15803d" : "#b91c1c",
              }}
            >
              {result.on_chain_status === "valid" ? "valid" : "revoked"}
            </span>
            {revoked && !valid && (
              <span style={{ color: "#666", fontSize: "0.9rem" }}> (or commitment mismatch)</span>
            )}
          </p>
        </div>
      )}
    </Layout>
  );
}

const card = {
  background: "#fff",
  padding: "20px",
  borderRadius: "8px",
  border: "1px solid #e5e5e5",
};

const labelStyle = { display: "block", fontSize: "0.85rem", color: "#444", marginBottom: "4px" };

const inputStyle = {
  width: "100%",
  padding: "10px 12px",
  fontSize: "1rem",
  border: "1px solid #ccc",
  borderRadius: "6px",
};

const btnPrimary = {
  marginTop: "12px",
  width: "100%",
  padding: "10px",
  fontSize: "1rem",
  background: "#2563eb",
  color: "#fff",
  border: "none",
  borderRadius: "6px",
  cursor: "pointer",
};

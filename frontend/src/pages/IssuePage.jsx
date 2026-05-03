import React, { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import Layout from "../components/Layout";
import { getToken, issueCredential } from "../api/client";

const defaultForm = {
  holder_address: "",
  gpa: "",
  degree_duration: "",
  enrollment_year: "",
  graduation_year: "",
  institution_freq: "",
};

export default function IssuePage() {
  const navigate = useNavigate();
  const [form, setForm] = useState(defaultForm);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);

  React.useEffect(() => {
    if (!getToken()) navigate("/login", { replace: true });
  }, [navigate]);

  const onChange = (e) => {
    const { name, value } = e.target;
    setForm((f) => ({ ...f, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setResult(null);
    setLoading(true);
    const payload = {
      holder_address: form.holder_address.trim(),
      credential_type: "degree",
      title: "Issued credential",
      gpa: form.gpa === "" ? null : Number(form.gpa),
      degree_duration: form.degree_duration === "" ? null : parseInt(form.degree_duration, 10),
      enrollment_year: form.enrollment_year === "" ? null : parseInt(form.enrollment_year, 10),
      graduation_year: form.graduation_year === "" ? null : parseInt(form.graduation_year, 10),
      institution_freq: form.institution_freq === "" ? null : parseInt(form.institution_freq, 10),
    };
    try {
      const data = await issueCredential(payload);
      setResult({ ok: true, data });
    } catch (err) {
      if (err.response?.status === 403 && err.response?.data) {
        setResult({ ok: false, data: err.response.data });
        return;
      }
      const msg =
        err.response?.data?.detail ||
        err.response?.data?.message ||
        err.message ||
        "Request failed";
      setError(typeof msg === "string" ? msg : JSON.stringify(msg));
    } finally {
      setLoading(false);
    }
  };

  const expl = result?.data?.ml_explanation;

  return (
    <Layout title="Issue credential">
      <p style={{ color: "#555", marginBottom: "16px", fontSize: "0.95rem" }}>
        Requires JWT with role <code>issuer</code>.{" "}
        <Link to="/login" style={{ color: "#2563eb" }}>
          Log in
        </Link>
      </p>
      <form onSubmit={handleSubmit} style={card}>
        {[
          ["holder_address", "Holder address (0x + 40 hex)", "text"],
          ["gpa", "GPA", "number"],
          ["degree_duration", "Degree duration (years)", "number"],
          ["enrollment_year", "Enrollment year", "number"],
          ["graduation_year", "Graduation year", "number"],
          ["institution_freq", "Institution frequency", "number"],
        ].map(([name, label, type]) => (
          <div key={name} style={{ marginBottom: "12px" }}>
            <label style={labelStyle}>{label}</label>
            <input
              name={name}
              type={type}
              step={type === "number" ? "any" : undefined}
              value={form[name]}
              onChange={onChange}
              required={name === "holder_address"}
              style={inputStyle}
            />
          </div>
        ))}
        {error && <p style={{ color: "#b91c1c", marginBottom: "8px" }}>{error}</p>}
        <button type="submit" disabled={loading} style={btnPrimary}>
          {loading ? "Submitting…" : "Issue credential"}
        </button>
      </form>

      {result?.ok && expl && (
        <div style={{ ...card, marginTop: "20px" }}>
          <h2 style={{ fontSize: "1.05rem", marginBottom: "12px" }}>ML outcome</h2>
          <Row label="fraud_score" value={expl.fraud_score} />
          <Row label="risk_level" value={expl.risk_level} />
          <Row label="status" value={result.data.status} />
          <p style={{ ...labelStyle, marginTop: "12px" }}>reasons</p>
          <ul style={{ margin: "4px 0 0 18px", fontSize: "0.95rem" }}>
            {(expl.reasons || []).length === 0 ? (
              <li style={{ color: "#666" }}>None</li>
            ) : (
              expl.reasons.map((r, i) => <li key={i}>{r}</li>)
            )}
          </ul>
          <p style={{ fontSize: "0.85rem", color: "#666", marginTop: "12px" }}>
            Credential id: <strong>{result.data.id}</strong>
          </p>
        </div>
      )}

      {result && !result.ok && (
        <div style={{ ...card, marginTop: "20px", borderColor: "#fecaca" }}>
          <h2 style={{ fontSize: "1.05rem", marginBottom: "12px", color: "#991b1b" }}>
            Blocked (high risk)
          </h2>
          <Row label="fraud_score" value={result.data.fraud_score} />
          <Row label="risk_level" value={result.data.risk_level} />
          <Row label="status" value={result.data.status} />
          <p style={{ ...labelStyle, marginTop: "12px" }}>reasons</p>
          <ul style={{ margin: "4px 0 0 18px" }}>
            {(result.data.reasons || []).map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}
    </Layout>
  );
}

function Row({ label, value }) {
  return (
    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "6px" }}>
      <span style={{ color: "#666" }}>{label}</span>
      <span style={{ fontWeight: 500 }}>{value != null ? String(value) : "—"}</span>
    </div>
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
  marginTop: "8px",
  width: "100%",
  padding: "10px",
  fontSize: "1rem",
  background: "#2563eb",
  color: "#fff",
  border: "none",
  borderRadius: "6px",
  cursor: "pointer",
};

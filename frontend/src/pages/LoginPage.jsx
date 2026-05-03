import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "../components/Layout";
import { login, getToken } from "../api/client";

export default function LoginPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  React.useEffect(() => {
    if (getToken()) navigate("/issue", { replace: true });
  }, [navigate]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(email.trim(), password);
      navigate("/issue", { replace: true });
    } catch (err) {
      const msg =
        err.response?.data?.detail ||
        err.response?.data?.message ||
        err.message ||
        "Login failed";
      setError(typeof msg === "string" ? msg : JSON.stringify(msg));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Layout title="Log in">
      <p style={{ color: "#555", marginBottom: "16px", fontSize: "0.95rem" }}>
        Use an account with role <code>issuer</code> to issue credentials (register via{" "}
        <code>POST /api/v1/users/register</code> or Swagger <code>/docs</code>).
      </p>
      <form onSubmit={handleSubmit} style={card}>
        <label style={label}>Email</label>
        <input
          type="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
          style={input}
        />
        <label style={{ ...label, marginTop: "12px" }}>Password</label>
        <input
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
          style={input}
        />
        {error && (
          <p style={{ color: "#b91c1c", marginTop: "12px", fontSize: "0.9rem" }}>{error}</p>
        )}
        <button type="submit" disabled={loading} style={btnPrimary}>
          {loading ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </Layout>
  );
}

const card = {
  background: "#fff",
  padding: "20px",
  borderRadius: "8px",
  border: "1px solid #e5e5e5",
};

const label = { display: "block", fontSize: "0.85rem", color: "#444", marginBottom: "4px" };

const input = {
  width: "100%",
  padding: "10px 12px",
  fontSize: "1rem",
  border: "1px solid #ccc",
  borderRadius: "6px",
};

const btnPrimary = {
  marginTop: "16px",
  width: "100%",
  padding: "10px",
  fontSize: "1rem",
  background: "#2563eb",
  color: "#fff",
  border: "none",
  borderRadius: "6px",
  cursor: "pointer",
};

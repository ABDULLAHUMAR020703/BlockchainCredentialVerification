import React from "react";
import { Link, useNavigate } from "react-router-dom";
import { getToken, logout } from "../api/client";

export default function Layout({ children, title }) {
  const navigate = useNavigate();
  const authed = Boolean(getToken());

  const handleLogout = () => {
    logout();
    navigate("/login", { replace: true });
  };

  return (
    <div style={styles.page}>
      <header style={styles.header}>
        <strong style={styles.brand}>TrustBlock</strong>
        <nav style={styles.nav}>
          <Link style={styles.link} to="/login">
            Login
          </Link>
          <Link style={styles.link} to="/issue">
            Issue
          </Link>
          <Link style={styles.link} to="/verify">
            Verify
          </Link>
          {authed && (
            <button type="button" style={styles.btnGhost} onClick={handleLogout}>
              Log out
            </button>
          )}
        </nav>
      </header>
      <main style={styles.main}>
        {title && <h1 style={styles.h1}>{title}</h1>}
        {children}
      </main>
    </div>
  );
}

const styles = {
  page: { minHeight: "100vh", background: "#f4f4f5" },
  header: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    padding: "12px 20px",
    background: "#fff",
    borderBottom: "1px solid #ddd",
  },
  brand: { fontSize: "1.1rem" },
  nav: { display: "flex", alignItems: "center", gap: "16px" },
  link: { color: "#2563eb", textDecoration: "none", fontSize: "0.95rem" },
  btnGhost: {
    border: "1px solid #ccc",
    background: "#fff",
    padding: "6px 12px",
    borderRadius: "6px",
    cursor: "pointer",
    fontSize: "0.9rem",
  },
  main: { maxWidth: "560px", margin: "0 auto", padding: "24px 20px 40px" },
  h1: { fontSize: "1.35rem", marginBottom: "16px", fontWeight: 600 },
};

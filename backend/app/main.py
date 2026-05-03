"""
FastAPI Application Entry Point
Registers all routers, middleware, and startup events.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import audit_logs, credentials, users, verification, storage

app = FastAPI(
    title="Credential Verification API",
    description="AI-enhanced blockchain credential verification system",
    version="1.0.0",
)

# --------------- Middleware ---------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------- Routers ---------------
app.include_router(users.router, prefix="/api/v1/users", tags=["Users"])
app.include_router(credentials.router, prefix="/api/v1/credentials", tags=["Credentials"])
app.include_router(verification.router, prefix="/api/v1/verify", tags=["Verification"])
app.include_router(storage.router, prefix="/api/v1/storage", tags=["Storage"])
app.include_router(audit_logs.router, prefix="/api/v1/logs", tags=["Audit"])


@app.get("/", tags=["Health"])
async def health_check():
    return {"status": "healthy", "service": "credential-verification-api"}

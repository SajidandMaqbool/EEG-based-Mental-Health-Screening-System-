from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.auth.auth_routes import router as auth_router
from backend.config import FRONTEND_ORIGINS
from backend.database import Base, add_missing_columns, engine
from backend.governance.audit_guard import protect_audit_logs
from backend.governance.routes import router as governance_router
from backend.preprocessing.eeg_routes import router as eeg_router
from backend.preprocessing.signal_routes import router as signal_router
from backend.ml.ml_routes import router as ml_router

# Automatically create database tables on startup
Base.metadata.create_all(bind=engine)
add_missing_columns()
protect_audit_logs(engine)

app = FastAPI(
    title="MindPulse - EEG Mental Health Screening API",
    description="Backend API covering Auth, License Upload, RBAC, Session Timeout, EEG Anonymization, Signal Preprocessing, and ML Screening (US-01 to US-21+).",
    version="1.0.0",
)

# CORS setup for frontend integration / cloud deployment
app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Routers
app.include_router(auth_router)
app.include_router(eeg_router)
app.include_router(signal_router)
app.include_router(ml_router)
app.include_router(governance_router)


@app.get("/", tags=["Health Check"])
def root():
    return {
        "status": "running",
        "service": "MindPulse Backend API",
        "docs_url": "/docs",
    }

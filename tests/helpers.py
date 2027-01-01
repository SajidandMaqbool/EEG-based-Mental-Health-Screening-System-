"""Shared test app, synthetic EEG files and user helpers."""
import os
import tempfile
from datetime import datetime, timedelta, timezone

WORKDIR = tempfile.mkdtemp()
os.chdir(WORKDIR)
os.environ.update(
    DATABASE_URL=os.getenv("TEST_DATABASE_URL", f"sqlite:///{WORKDIR}/test.db"),
    SECRET_KEY="test-only",
    ADMIN_EMAILS="admin@example.com",
    ENVIRONMENT="development",
    SMTP_EMAIL="",
    SMTP_PASSWORD="",
)

import numpy as np
from fastapi.testclient import TestClient

from backend.database import SessionLocal
from backend.main import app
from backend.models import User

client = TestClient(app)
PASSWORD = "password123"
CHANNELS = ("Fp1 Fp2 F7 F3 Fz F4 F8 T3 C3 Cz C4 T4 T5 P3 Pz P4 T6 O1 O2").split()
PDF = ("license.pdf", b"%PDF-1.4 test", "application/pdf")


def make_edf(seconds=20, sfreq=250, flat=(), loud=(), channels=CHANNELS):
    """A synthetic EDF with a patient name in the header."""
    rng = np.random.default_rng(0)
    t = np.arange(seconds * sfreq) / sfreq
    shared = np.cumsum(rng.normal(size=t.size))
    shared = (shared - shared.mean()) / shared.std() * 5
    rows = []
    for i, _ in enumerate(channels):
        x = shared + rng.normal(0, 4, t.size) + (4 + i * 0.3) * np.sin(2 * np.pi * 10 * t + i)
        if i in flat:
            x = np.zeros_like(x)
        if i in loud:
            x = rng.normal(0, 400, t.size)
        rows.append(np.clip(x / 1000 * 32767, -32768, 32767).astype("<i2"))
    n = len(channels)
    f = lambda v, w: str(v).ljust(w)
    head = f("0", 8) + f("MRN77 F 02-MAY-1990 Ayesha_Khan", 80) + f("Startdate 03-MAR-2026 HOSP Tech_Ali", 80)
    head += "03.03.2610.20.30" + f(256 * (n + 1), 8) + f("", 44) + f(seconds, 8) + f(1, 8) + f(n, 4)
    for values, width in [
        ([f"EEG {c}-REF" for c in channels], 16), ([""] * n, 80), (["uV"] * n, 8), ([-1000] * n, 8),
        ([1000] * n, 8), ([-32768] * n, 8), ([32767] * n, 8), ([""] * n, 80), ([sfreq] * n, 8), ([""] * n, 32),
    ]:
        head += "".join(f(v, width) for v in values)
    data = np.array(rows).reshape(n, seconds, sfreq).transpose(1, 0, 2)
    return head.encode("ascii") + data.tobytes()


def register(email, role="clinician"):
    return client.post(
        "/auth/register", json=dict(full_name="Test User", email=email, password=PASSWORD, role=role)
    )


def login(email):
    res = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    assert res.json()["requires_2fa"], res.text
    with SessionLocal() as db:
        code = db.query(User).filter(User.email == email).one().otp_code
    res = client.post("/auth/verify-2fa", json={"email": email, "otp_code": code})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def user_id(email):
    with SessionLocal() as db:
        return db.query(User).filter(User.email == email).one().id


def set_status(admin, email, status, reason=None):
    return client.patch(
        f"/auth/admin/users/{user_id(email)}/verify", headers=admin,
        json={"status": status, "rejection_reason": reason},
    )


def upload(headers, content, name="Ayesha Khan.edf", **data):
    return client.post("/eeg/upload", headers=headers, files={"file": (name, content)}, data=data)

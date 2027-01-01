"""Acceptance tests for US-01 to US-25. Run from the repo root: python -m pytest"""
import os
import tempfile
from datetime import datetime, timedelta, timezone

WORKDIR = tempfile.mkdtemp()
os.chdir(WORKDIR)
os.environ.update(
    DATABASE_URL=f"sqlite:///{WORKDIR}/test.db",
    SECRET_KEY="test-only",
    ADMIN_EMAILS="admin@example.com",
    ENVIRONMENT="development",
    SMTP_EMAIL="",
    SMTP_PASSWORD="",
)

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.database import SessionLocal
from backend.main import app
from backend.models import AuditLog, EEGRecord, User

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


@pytest.fixture(scope="module")
def admin():
    assert register("admin@example.com", "admin").status_code == 201
    return login("admin@example.com")


@pytest.fixture(scope="module")
def doctor(admin):
    register("doc@example.com")
    set_status(admin, "doc@example.com", "Approved")
    return login("doc@example.com")


@pytest.fixture(scope="module")
def other_doctor(admin):
    register("other@example.com")
    set_status(admin, "other@example.com", "Approved")
    return login("other@example.com")


def upload(headers, content, name="Ayesha Khan.edf", **data):
    return client.post("/eeg/upload", headers=headers, files={"file": (name, content)}, data=data)


@pytest.fixture(scope="module")
def record(doctor):
    res = upload(doctor, make_edf(loud=[9]))
    assert res.status_code == 201, res.text
    rid = res.json()["id"]
    return next(r for r in client.get("/eeg/records", headers=doctor).json() if r["id"] == rid)


def test_us01_invalid_login_and_admin_rules(admin):
    assert client.post("/auth/login", data={"username": "no@x.com", "password": "x"}).status_code == 401
    assert register("intruder@example.com", "admin").status_code == 403


def test_us01_otp_is_cancelled_after_five_wrong_codes():
    register("otp@example.com")
    client.post("/auth/login", data={"username": "otp@example.com", "password": PASSWORD})
    with SessionLocal() as db:
        code = db.query(User).filter(User.email == "otp@example.com").one().otp_code
    for _ in range(5):
        client.post("/auth/verify-2fa", json={"email": "otp@example.com", "otp_code": "000000"})
    res = client.post("/auth/verify-2fa", json={"email": "otp@example.com", "otp_code": code})
    assert res.status_code == 400


def test_us02_us03_license_review(admin):
    register("new@example.com")
    doc = login("new@example.com")
    assert client.post("/eeg/subjects", headers=doc, json={"age_group": "18-25", "biological_sex": "Male"}).status_code == 403
    assert upload(doc, make_edf()).status_code == 403
    fake = {"file": ("x.pdf", b"not a pdf")}
    assert client.post("/auth/upload-license", headers=doc, files=fake, data={"pmdc_number": "12345-P"}).status_code == 400
    res = client.post("/auth/upload-license", headers=doc, files={"file": PDF, "degree": PDF}, data={"pmdc_number": "12345-p"})
    assert res.status_code == 200, res.text
    uid = user_id("new@example.com")
    for kind in ("license", "degree"):
        assert client.get(f"/auth/admin/users/{uid}/license?doc={kind}", headers=admin).content == PDF[1]
    assert client.get(f"/auth/admin/users/{uid}/license", headers=doc).status_code == 403
    set_status(admin, "new@example.com", "Rejected", "Blurry")
    me = client.get("/auth/me", headers=doc).json()
    assert (me["verification_status"], me["rejection_reason"], me["pmdc_number"]) == ("Rejected", "Blurry", "12345-P")


def test_us04_suspended_user_is_blocked_and_can_be_restored(admin):
    register("sus@example.com")
    headers = login("sus@example.com")
    assert set_status(admin, "sus@example.com", "Suspended", "Compromised").json()["is_suspended"]
    assert client.get("/auth/me", headers=headers).status_code == 403
    assert client.post("/auth/login", data={"username": "sus@example.com", "password": PASSWORD}).status_code == 403
    set_status(admin, "sus@example.com", "Approved")
    assert client.get("/auth/me", headers=headers).status_code == 200


def test_us05_polling_does_not_keep_session_alive():
    register("idle@example.com")
    headers = login("idle@example.com")

    def set_idle(minutes):
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == "idle@example.com").one()
            user.last_active_at = datetime.now(timezone.utc) - timedelta(minutes=minutes)
            db.commit()

    set_idle(14)
    client.get("/auth/notifications", headers={**headers, "X-Background": "1"})
    with SessionLocal() as db:
        last = db.query(User).filter(User.email == "idle@example.com").one().last_active_at
    assert datetime.now(timezone.utc) - last.replace(tzinfo=timezone.utc) > timedelta(minutes=13)
    set_idle(16)
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert client.get("/auth/me", headers=login("idle@example.com")).status_code == 200


def test_us05_login_without_2fa_after_idle():
    register("no2fa@example.com")
    client.post("/auth/2fa/toggle", headers=login("no2fa@example.com"), json={"enabled": False})
    with SessionLocal() as db:
        db.query(User).filter(User.email == "no2fa@example.com").update(
            {"last_active_at": datetime.now(timezone.utc) - timedelta(hours=2)}
        )
        db.commit()
    token = client.post("/auth/login", data={"username": "no2fa@example.com", "password": PASSWORD}).json()["access_token"]
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_us06_no_personal_data_is_stored(record):
    from pathlib import Path

    for path in Path("uploads").rglob("*.*"):
        content = path.read_bytes()
        for secret in (b"Ayesha", b"MRN77", b"1990", b"Tech_Ali", b"HOSP"):
            assert secret not in content, (path, secret)
    with SessionLocal() as db:
        assert "Ayesha" not in db.get(EEGRecord, record["id"]).original_filename


def test_us08_us15_to_us25_background_screening(doctor, record):
    assert record["processing_status"] == "completed", record
    assert record["risk_level"] in {"Low", "Moderate", "High"}
    assert record["faa_index"] is not None
    url = f"/preprocessing/records/{record['id']}/run-all"
    details = client.post(url, headers=doctor).json()["details"]
    assert details["sampling_rate_hz"] == 256
    assert details["bad_channels_interpolated"] == ["Cz"]
    assert details["ica_status"] == "completed"
    result = client.post(f"/ml/records/{record['id']}/predict", headers=doctor).json()["screening_result"]
    assert abs(sum(b["relative_percent"] for b in result["psd_table"]) - 100) < 0.1
    assert len(result["hjorth_parameters"]["per_channel"]["activity"]) == 19
    assert result["spectral_coherence"]["pair_count"] == 8
    assert result["frontal_alpha_asymmetry"]["F3_F4"] is not None


def test_records_are_private_to_their_owner(other_doctor, record):
    rid, code = record["id"], record["subject_id"]
    assert client.post(f"/ml/records/{rid}/predict", headers=other_doctor).status_code == 404
    assert client.post(f"/preprocessing/records/{rid}/run-all", headers=other_doctor).status_code == 404
    assert client.get(f"/eeg/records/{rid}/status", headers=other_doctor).status_code == 404
    assert client.get(f"/eeg/subjects/{code}/timeline", headers=other_doctor).status_code == 404
    assert upload(other_doctor, make_edf(), subject_id=code).status_code == 404


def test_researcher_is_read_only_and_needs_approval(admin, record):
    register("res@example.com", "researcher")
    headers = login("res@example.com")
    assert client.get("/eeg/records", headers=headers).json() == []
    set_status(admin, "res@example.com", "Approved")
    assert record["id"] in [r["id"] for r in client.get("/eeg/records", headers=headers).json()]
    assert upload(headers, make_edf()).status_code == 403
    url = f"/eeg/subjects/{record['subject_id']}"
    assert client.delete(url, headers=headers, params={"confirm": True}).status_code == 403


def test_us09_follow_up_and_manual_risk_tag_is_kept(doctor, record):
    res = upload(doctor, make_edf(), subject_id=record["subject_id"], risk_level="High")
    assert res.json()["session_number"] == 2
    timeline = client.get(f"/eeg/subjects/{record['subject_id']}/timeline", headers=doctor).json()
    assert [s["session_number"] for s in timeline["timeline"]] == [1, 2]
    assert timeline["timeline"][1]["risk_level"] == "High"


def test_us12_us13_us14_bad_files(doctor):
    files = [
        ("files", ("good.edf", make_edf())),
        ("files", ("broken.edf", b"garbage" * 100)),
        ("files", ("few.edf", make_edf(channels=CHANNELS[:4]))),
    ]
    res = client.post("/eeg/upload-batch", headers=doctor, files=files).json()
    assert (res["succeeded_count"], res["failed_count"]) == (1, 2)
    flat = upload(doctor, make_edf(flat=range(19))).json()
    status = client.get(f"/eeg/records/{flat['id']}/status", headers=doctor).json()
    assert status["processing_status"] == "failed" and "Flat-line" in status["processing_error"]


def test_us10_admin_archive_and_delete(admin, doctor):
    from pathlib import Path

    code = upload(doctor, make_edf()).json()["subject_id"]
    url = f"/eeg/subjects/{code}"
    assert client.delete(url, headers=admin).status_code == 400
    assert client.patch(f"{url}/archive", headers=admin, params={"confirm": True}).status_code == 200
    assert code not in [s["subject_code"] for s in client.get("/eeg/subjects", headers=doctor).json()]
    listed = client.get("/eeg/subjects", headers=admin, params={"include_archived": True}).json()
    assert code in [s["subject_code"] for s in listed]
    assert client.delete(url, headers=admin, params={"confirm": True}).status_code == 200
    assert not list(Path("uploads").rglob(f"{code}*"))


def test_actions_are_audited():
    with SessionLocal() as db:
        actions = {a.action for a in db.query(AuditLog).all()}
    assert {"LOGIN_SUCCESS", "LOGIN_FAILED", "LICENSE_VIEWED", "USER_SUSPENDED", "EEG_UPLOADED_QUEUED"} <= actions


def test_old_database_gets_new_columns():
    from sqlalchemy import text

    from backend.database import add_missing_columns, engine

    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE eeg_records DROP COLUMN faa_index"))
    add_missing_columns()
    with engine.begin() as conn:
        conn.execute(text("SELECT faa_index FROM eeg_records"))

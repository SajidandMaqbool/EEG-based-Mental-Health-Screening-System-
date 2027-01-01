"""Acceptance tests for US-01 to US-25. Run from the repo root: python -m pytest"""
from datetime import datetime, timedelta, timezone

import pytest

from tests.helpers import (
    CHANNELS, PASSWORD, PDF, client, login, make_edf, register, set_status, upload, user_id,
)
from backend.database import SessionLocal
from backend.models import AuditLog, EEGRecord, User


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
    last = last if last.tzinfo else last.replace(tzinfo=timezone.utc)  # SQLite drops the zone
    assert datetime.now(timezone.utc) - last > timedelta(minutes=13)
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


def test_researcher_cannot_upload(admin):
    register("res@example.com", "researcher")
    headers = login("res@example.com")
    set_status(admin, "res@example.com", "Approved")
    assert client.get("/eeg/records", headers=headers).json() == []
    assert upload(headers, make_edf()).status_code == 403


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

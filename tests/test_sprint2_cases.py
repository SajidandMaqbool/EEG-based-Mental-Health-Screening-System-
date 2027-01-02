"""Sprint 2 test cases TID21 to TID30, one per completed user story US-21 to US-30.

Each test keeps the values it observed in RESULTS; set TID2_REPORT=<file.json> to save them.
"""
import json
import os
from pathlib import Path

import numpy as np
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from backend.database import engine
from backend.ml import predictor as ml
from tests.conftest import approved
from tests.helpers import CHANNELS, PASSWORD, client, make_edf, set_status, upload, user_id

FS = 256
RESULTS: dict[str, dict] = {}


@pytest.fixture(scope="module", autouse=True)
def save_report():
    yield
    if os.getenv("TID2_REPORT"):
        Path(os.environ["TID2_REPORT"]).write_text(json.dumps(RESULTS, indent=1))


def sine(freq, amp=10.0, seconds=30):
    return amp * np.sin(2 * np.pi * freq * np.arange(seconds * FS) / FS)


def screening(headers, content):
    record = upload(headers, content).json()
    res = client.post(f"/ml/records/{record['id']}/predict", headers=headers)
    assert res.status_code == 200, res.text
    return record, res.json()["screening_result"]


def test_tid21_band_power():
    freqs, psd = ml._welch(np.array([sine(10)]), FS)
    table = {r["band"]: r for r in ml.extract_psd_table(psd, freqs)}
    total = round(sum(r["relative_percent"] for r in table.values()), 1)
    RESULTS["TID21"] = dict(bands=len(table), alpha_uv2=round(table["alpha"]["absolute_uv2"], 1),
                            alpha_percent=table["alpha"]["relative_percent"], total_percent=total)
    assert len(table) == 5 and abs(total - 100) < 0.1
    assert table["alpha"]["absolute_uv2"] == pytest.approx(50, rel=0.05)  # Power of a 10 uV sine
    assert table["alpha"]["relative_percent"] > 95


def test_tid22_differential_entropy():
    noise = np.random.default_rng(1).normal(0, 5, (2, 60 * FS))
    one, two = (ml.extract_differential_entropy(noise * k, FS) for k in (1, 2))
    gain = round(two["alpha_de_mean"] - one["alpha_de_mean"], 3)
    RESULTS["TID22"] = dict(values=len(one), gain=gain)
    assert len(one) == 10 and gain == pytest.approx(np.log(2), abs=0.002)


def test_tid23_hjorth():
    result = ml.extract_hjorth_parameters(np.array([sine(10), sine(20)]))
    mobility = result["per_channel"]["mobility"]
    expected = [2 * np.sin(np.pi * f / FS) for f in (10, 20)]
    RESULTS["TID23"] = dict(activity=round(result["per_channel"]["activity"][0], 1), mobility=mobility,
                            complexity=result["per_channel"]["complexity"][0])
    assert result["channel_count"] == 2
    assert result["per_channel"]["activity"][0] == pytest.approx(50, rel=0.01)
    assert mobility == pytest.approx(expected, rel=0.01)
    assert result["per_channel"]["complexity"][0] == pytest.approx(1, abs=0.02)


def test_tid24_frontal_asymmetry():
    names = ["F3", "F4", "F7", "F8"]
    data = np.array([sine(10), sine(10, 20), sine(10), sine(10, 20)])
    freqs, psd = ml._welch(data, FS)
    value = ml.extract_frontal_alpha_asymmetry(psd, freqs, names)["mean_faa"]
    missing = ml.extract_frontal_alpha_asymmetry(psd[:1], freqs, ["F3"])["mean_faa"]
    RESULTS["TID24"] = dict(faa=value, missing=missing)
    assert value == pytest.approx(np.log(4), abs=0.001) and missing is None


def test_tid25_coherence():
    rng = np.random.default_rng(2)
    shared = rng.normal(size=60 * FS)
    same = ml.extract_spectral_coherence(np.array([shared, shared]), FS, ["F3", "F4"])
    apart = ml.extract_spectral_coherence(rng.normal(size=(2, 60 * FS)), FS, ["F3", "F4"])
    RESULTS["TID25"] = dict(same=same["overall_coherence"], independent=apart["overall_coherence"])
    assert same["overall_coherence"] > 0.99 and apart["overall_coherence"] < 0.1


def test_tid21_to_25_saved_with_record(doctor):
    _, result = screening(doctor, make_edf())
    assert len(result["psd_table"]) == 5
    assert result["hjorth_parameters"]["channel_count"] == len(CHANNELS)
    assert result["spectral_coherence"]["pair_count"] == 8
    RESULTS["RECORD"] = dict(channels=len(CHANNELS), pairs=8)


def test_tid26_suspension(admin):
    headers = approved(admin, "tid26@example.com")
    get = lambda: client.get("/eeg/records", headers=headers).status_code
    before = get()
    set_status(admin, "tid26@example.com", "Suspended", "Compromised")
    suspended = get()
    login = client.post("/auth/login", data={"username": "tid26@example.com", "password": PASSWORD}).status_code
    set_status(admin, "tid26@example.com", "Approved")
    RESULTS["TID26"] = dict(before=before, suspended=suspended, login=login, restored=get())
    assert list(RESULTS["TID26"].values()) == [200, 403, 403, 200]


def test_tid27_analytics(admin, doctor):
    get = lambda: client.get("/admin/analytics", headers=admin)
    before = get().json()
    upload(doctor, make_edf())
    after = get().json()
    denied = client.get("/admin/analytics", headers=doctor).status_code
    added = after["screenings_processed"] - before["screenings_processed"]
    RESULTS["TID27"] = dict(added=added, storage_grew=after["storage_bytes"] > before["storage_bytes"], clinician=denied)
    assert list(RESULTS["TID27"].values()) == [1, True, 403]


def test_tid28_audit_log(admin):
    client.post("/auth/login", data={"username": "tid28@example.com", "password": "bad"})
    logs = client.get("/admin/audit-logs", headers=admin, params={"failed_only": True}).json()["logs"]
    blocked = []
    for sql in ("UPDATE audit_logs SET action = 'X'", "DELETE FROM audit_logs"):
        with pytest.raises(DBAPIError, match="append-only"), engine.begin() as conn:
            conn.execute(text(sql))
        blocked.append(sql.split()[0])
    RESULTS["TID28"] = dict(action=logs[0]["action"], email=logs[0]["user_email"], blocked=blocked)
    assert logs[0]["action"] == "LOGIN_FAILED" and logs[0]["user_email"] == "tid28@example.com"


def test_tid29_clinic_scope(admin):
    staff = {}
    for name in ("one", "two"):
        email = f"tid29{name}@example.com"
        staff[name] = approved(admin, email)
        cid = client.post("/admin/clinics", headers=admin, json={"name": f"TID29 {name}"}).json()["id"]
        res = client.patch(f"/admin/users/{user_id(email)}/assignment", headers=admin, json={"clinic_id": cid})
        assert res.status_code == 200
    record = upload(staff["one"], make_edf()).json()["id"]
    sees = {k: record in [r["id"] for r in client.get("/eeg/records", headers=h).json()] for k, h in staff.items()}
    other = client.post(f"/ml/records/{record}/predict", headers=staff["two"]).status_code
    RESULTS["TID29"] = dict(own=sees["one"], other=sees["two"], open_other=other)
    assert list(RESULTS["TID29"].values()) == [True, False, 404]


def test_tid30_release_label(admin, doctor):
    active = lambda: client.get("/report-settings/active", headers=doctor).json()
    original = active()["model_version"]
    first, _ = screening(doctor, make_edf())
    new = {"name": "TID30", "disclaimer": "Updated wording used by test case 30.", "model_version": "TID30 v2"}
    client.post("/admin/report-templates", headers=admin, json=new)
    _, second = screening(doctor, make_edf())
    old = client.post(f"/ml/records/{first['id']}/predict", headers=doctor).json()["screening_result"]
    RESULTS["TID30"] = dict(new=second["model_version"], wording=second["disclaimer"] == new["disclaimer"], old=old["model_version"])
    previous = next(t for t in client.get("/admin/report-templates", headers=admin).json() if t["model_version"] == original)
    client.post(f"/admin/report-templates/{previous['id']}/activate", headers=admin)
    assert list(RESULTS["TID30"].values()) == ["TID30 v2", True, original]

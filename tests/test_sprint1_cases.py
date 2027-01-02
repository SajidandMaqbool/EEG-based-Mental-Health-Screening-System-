"""Sprint 1 test cases TID1 to TID20, one per user story US-01 to US-20.

Each test keeps the values it observed in RESULTS; set TID_REPORT=<file.json> to save them.
"""
import io
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import mne
import numpy as np
import pytest
from PIL import Image

from backend.database import SessionLocal
from backend.models import EEGRecord, User
from backend.preprocessing import signal_pipeline as sp
from tests.conftest import approved
from tests.helpers import CHANNELS, PASSWORD, PDF, client, login, make_edf, register, set_status, upload, user_id

RESULTS: dict[str, dict] = {}


@pytest.fixture(scope="module", autouse=True)
def save_report():
    yield
    if os.getenv("TID_REPORT"):
        Path(os.environ["TID_REPORT"]).write_text(json.dumps(RESULTS, indent=1))


@pytest.fixture(scope="module")
def clinician(admin):
    return approved(admin, "sprint1@example.com")


def status_of(headers, record):
    return client.get(f"/eeg/records/{record['id']}/status", headers=headers).json()


def raw_eeg(signals_uv, sfreq=256.0):
    info = mne.create_info(CHANNELS[: len(signals_uv)], sfreq, "eeg")
    return mne.io.RawArray(np.asarray(signals_uv) * 1e-6, info, verbose=False)


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


def test_tid1_register_and_login(admin):
    created = register("tid1@example.com").status_code
    wrong = client.post("/auth/login", data={"username": "tid1@example.com", "password": "bad"}).status_code
    me = client.get("/auth/me", headers=login("tid1@example.com")).status_code
    RESULTS["TID1"] = dict(registered=created, wrong_password=wrong, signed_in=me)
    assert (created, wrong, me) == (201, 401, 200)


def test_tid2_license_upload():
    register("tid2@example.com")
    headers = login("tid2@example.com")
    picture = io.BytesIO()
    Image.new("RGB", (600, 400), "white").save(picture, "PNG")
    send = lambda f: client.post("/auth/upload-license", headers=headers, files={"file": f}, data={"pmdc_number": "12345-P"})
    png = send(("license.png", picture.getvalue()))
    fake = send(("license.pdf", b"plain text"))
    large = send(("license.pdf", b"%PDF-" + b"0" * (5 * 1024 * 1024 + 1)))
    RESULTS["TID2"] = dict(png=png.status_code, status=png.json()["verification_status"], fake=fake.status_code, large=large.status_code)
    assert list(RESULTS["TID2"].values()) == [200, "Pending", 400, 400]


def test_tid3_admin_reviews_license(admin):
    register("tid3@example.com")
    headers = login("tid3@example.com")
    client.post("/auth/upload-license", headers=headers, files={"file": PDF}, data={"pmdc_number": "77777-P"})
    view = client.get(f"/auth/admin/users/{user_id('tid3@example.com')}/license", headers=admin).status_code
    seen = []
    for status in ("Rejected", "Approved"):
        set_status(admin, "tid3@example.com", status, "Unclear scan")
        seen.append(client.get("/auth/me", headers=headers).json()["verification_status"])
    RESULTS["TID3"] = dict(view=view, statuses=seen)
    assert view == 200 and seen == ["Rejected", "Approved"]


def test_tid4_role_based_access(admin, clinician):
    RESULTS["TID4"] = dict(
        admin_list=client.get("/auth/admin/users", headers=admin).status_code,
        clinician_list=client.get("/auth/admin/users", headers=clinician).status_code,
        role=client.get("/auth/me", headers=clinician).json()["role"],
    )
    assert list(RESULTS["TID4"].values()) == [200, 403, "clinician"]


def test_tid5_session_lock():
    register("tid5@example.com")
    headers = login("tid5@example.com")
    codes = {}
    for minutes in (14, 16):
        with SessionLocal() as db:
            db.query(User).filter(User.email == "tid5@example.com").update(
                {"last_active_at": datetime.now(timezone.utc) - timedelta(minutes=minutes)}
            )
            db.commit()
        codes[f"after_{minutes}_min"] = client.get("/auth/me", headers=headers).status_code
    RESULTS["TID5"] = codes
    assert codes == {"after_14_min": 200, "after_16_min": 401}


def test_tid6_anonymization(clinician):
    content = make_edf()
    record = upload(clinician, content).json()
    stored = (Path("uploads/eeg_anonymized") / record["sanitized_filename"]).read_bytes()
    RESULTS["TID6"] = dict(before=b"Ayesha" in content, after=b"Ayesha" in stored, subject_format=record["subject_id"][:5], signal_unchanged=stored[256:] == content[256:])
    assert list(RESULTS["TID6"].values()) == [True, False, "SUBJ-", True]


def test_tid7_subject_profile(clinician):
    send = lambda score: client.post("/eeg/subjects", headers=clinician, json={"age_group": "26-35", "biological_sex": "Female", "baseline_phq9": score})
    ok, bad = send(14), send(28)
    RESULTS["TID7"] = dict(created=ok.status_code, code=ok.json()["subject_code"][:5], phq9=ok.json()["baseline_phq9"], out_of_range=bad.status_code)
    assert list(RESULTS["TID7"].values()) == [201, "SUBJ-", 14, 422]


def test_tid8_search_and_filter(clinician):
    record = upload(clinician, make_edf(), risk_level="High").json()
    get = lambda **p: [r["id"] for r in client.get("/eeg/records", headers=clinician, params=p).json()]
    today = datetime.now(timezone.utc)
    RESULTS["TID8"] = dict(
        by_subject=get(subject_id=record["subject_id"]) == [record["id"]],
        by_risk=record["id"] in get(risk_level="High") and record["id"] not in get(risk_level="Low"),
        by_date=record["id"] in get(start_date=(today - timedelta(days=1)).isoformat()),
        future_date=get(start_date=(today + timedelta(days=1)).isoformat()) == [],
    )
    assert all(RESULTS["TID8"].values())


def test_tid9_follow_up_timeline(clinician):
    first = upload(clinician, make_edf()).json()
    second = upload(clinician, make_edf(), subject_id=first["subject_id"]).json()
    line = client.get(f"/eeg/subjects/{first['subject_id']}/timeline", headers=clinician).json()
    RESULTS["TID9"] = dict(second_session=second["session_number"], timeline=[s["session_number"] for s in line["timeline"]])
    assert RESULTS["TID9"] == dict(second_session=2, timeline=[1, 2])


def test_tid10_archive_and_delete(admin, clinician):
    code = upload(clinician, make_edf()).json()["subject_id"]
    url = f"/eeg/subjects/{code}"
    RESULTS["TID10"] = dict(
        without_confirm=client.delete(url, headers=admin).status_code,
        archive=client.patch(f"{url}/archive", headers=admin, params={"confirm": True}).status_code,
        delete=client.delete(url, headers=admin, params={"confirm": True}).status_code,
        files_left=len(list(Path("uploads").rglob(f"{code}*"))),
    )
    assert list(RESULTS["TID10"].values()) == [400, 200, 200, 0]


def test_tid11_upload_formats(clinician):
    RESULTS["TID11"] = dict(edf=upload(clinician, make_edf()).status_code, jpg=upload(clinician, b"x" * 500, "scan.jpg").status_code, empty=upload(clinician, b"", "a.edf").status_code)
    assert list(RESULTS["TID11"].values()) == [201, 400, 400]


def test_tid12_header_validation(clinician):
    broken = upload(clinician, b"garbage" * 100)
    few = upload(clinician, make_edf(channels=CHANNELS[:4]))
    RESULTS["TID12"] = dict(broken=broken.status_code, broken_message=broken.json()["detail"], few=few.status_code, few_message=few.json()["detail"])
    assert broken.status_code == few.status_code == 400


def test_tid13_flat_line(clinician):
    state = status_of(clinician, upload(clinician, make_edf(flat=range(19))).json())
    RESULTS["TID13"] = dict(status=state["processing_status"], message=state["processing_error"])
    assert state["processing_status"] == "failed" and "Flat-line" in state["processing_error"]


def test_tid14_batch_upload(clinician):
    files = [("files", (f"{i}.edf", make_edf())) for i in range(2)] + [("files", ("bad.edf", b"garbage" * 100))]
    res = client.post("/eeg/upload-batch", headers=clinician, files=files).json()
    RESULTS["TID14"] = dict(total=res["total_files"], saved=res["succeeded_count"], failed=res["failed_count"])
    assert RESULTS["TID14"] == dict(total=3, saved=2, failed=1)


def test_tid15_background_processing(clinician):
    created = upload(clinician, make_edf()).json()
    done = status_of(clinician, created)
    RESULTS["TID15"] = dict(at_response=created["processing_status"], afterwards=done["processing_status"])
    assert RESULTS["TID15"] == dict(at_response="queued", afterwards="completed")


def test_tid16_resampling(clinician):
    record = upload(clinician, make_edf(sfreq=500)).json()
    report = client.post(f"/preprocessing/records/{record['id']}/run-all", headers=clinician).json()["details"]
    RESULTS["TID16"] = dict(before=report["original_sampling_rate_hz"], after=report["sampling_rate_hz"])
    assert RESULTS["TID16"] == dict(before=500, after=256)


def tone_left(freq):
    """Share of a pure tone that survives the filters, in percent."""
    t = np.arange(0, 60, 1 / 256)
    raw = raw_eeg([50 * np.sin(2 * np.pi * freq * t)] * 4)
    before = rms(raw.get_data())
    sp.resample_and_filter(raw)
    return round(100 * rms(raw.get_data()[:, 2560:-2560]) / before, 1)


def test_tid17_bandpass():
    # At least 20 dB (90%) attenuation outside the 0.5-45 Hz band
    RESULTS["TID17"] = {f"{f} Hz": tone_left(f) for f in (0.1, 10, 70)}
    assert max(RESULTS["TID17"]["0.1 Hz"], RESULTS["TID17"]["70 Hz"]) <= 10 and RESULTS["TID17"]["10 Hz"] > 95


def test_tid18_notch():
    RESULTS["TID18"] = {f"{f} Hz": tone_left(f) for f in (50, 40)}
    assert RESULTS["TID18"]["50 Hz"] < 2 and RESULTS["TID18"]["40 Hz"] > 90


def test_tid19_ica_removes_blinks():
    rng = np.random.default_rng(1)
    t = np.arange(0, 60, 1 / 256)
    sources = np.cumsum(rng.normal(size=(8, t.size)), axis=1)
    sources = (sources - sources.mean(1, keepdims=True)) / sources.std(1, keepdims=True)
    brain = rng.normal(size=(19, 8)) @ sources * 4 + rng.normal(0, 2, (19, t.size))
    blink = sum(np.exp(-((t - c) ** 2) / 0.01) for c in np.arange(2, 59, 4)) * 200
    weight = np.array([1, 1, 0.5, 0.5, 0.5, 0.5, 0.5] + [0.05] * 12)
    raw = raw_eeg(brain + weight[:, None] * blink)
    sp.resample_and_filter(raw)
    sp._apply_montage(raw)
    centres = [int(c * 256) for c in np.arange(2, 59, 4)]
    peak = lambda: float(np.mean([raw.get_data()[0, c] for c in centres]) * 1e6)
    before = peak()
    removed, state = sp._remove_artifacts(raw, 0, [])
    RESULTS["TID19"] = dict(components_removed=removed, state=state, blink_before_uv=round(before, 1), blink_after_uv=round(peak(), 1))
    assert state == "completed" and abs(peak()) < 0.2 * before


def test_tid20_bad_channel(clinician):
    record = upload(clinician, make_edf(loud=[9])).json()
    report = client.post(f"/preprocessing/records/{record['id']}/run-all", headers=clinician).json()["details"]
    RESULTS["TID20"] = dict(faulty="Cz", interpolated=report["bad_channels_interpolated"], unrepaired=report["bad_channels_unrepaired"])
    assert report["bad_channels_interpolated"] == ["Cz"]

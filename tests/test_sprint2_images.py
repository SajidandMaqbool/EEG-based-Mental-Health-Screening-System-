"""Sprint 2 test cases TID31 to TID35 (US-31 to US-35)."""
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pytest

from backend.ml import artifacts, cnn
from backend.ml import spectrograms as sp
from backend.preprocessing.signal_pipeline import InvalidSignalError
from tests.conftest import approved
from tests.helpers import CHANNELS, client, make_edf, upload

FS = 256


def signal(seconds=60, channels=19, freq=10):
    t = np.arange(seconds * FS) / FS
    return np.random.default_rng(0).normal(0, 1, (channels, t.size)) + 20 * np.sin(2 * np.pi * freq * t)


def images_of(record, headers, **params):
    return client.get(f"/ml/records/{record['id']}/images", headers=headers, params=params)


def saved_files(record):
    return sorted(p.name for p in artifacts.ARTIFACT_DIR.glob(f"{Path(record['sanitized_filename']).stem}*"))


@pytest.mark.parametrize("method", ["stft", "cwt"])
def test_tid31_tid32_images(method):
    images, settings = sp.build_images(method, signal(), FS)
    freqs = sp.frequencies()
    assert images.shape[:3] == (15, 19, len(freqs)) and settings["epochs"] == 15
    assert freqs[0] == 0.5 and freqs[-1] == 45
    assert images.min() >= 0 and images.max() <= 1
    for hz in (10, 20):
        peak = freqs[sp.build_images(method, signal(8, 2, hz), FS)[0][0, 0].mean(axis=1).argmax()]
        assert peak == pytest.approx(hz, abs=1)
    assert np.array_equal(images, sp.build_images(method, signal(), FS)[0])


def test_tid31_only_clean_epochs():
    data = signal(20)
    data[4, 5 * FS] = 900
    assert sp.build_images("stft", data, FS)[1]["epochs_rejected"] == 1
    with pytest.raises(InvalidSignalError, match="No clean"):
        sp.build_images("stft", data * 100, FS)


def test_tid31_noise_outside_the_grid_is_ignored(tmp_path, monkeypatch):
    """The dataset has extra channels such as A2-A1. They must not reject a whole recording."""
    from backend.preprocessing import signal_pipeline

    monkeypatch.setattr(signal_pipeline, "PREPROCESSED_DIR", tmp_path)
    (tmp_path / "a.edf").write_bytes(make_edf(channels=(*CHANNELS, "A2-A1", "23A-23R"), loud=(19, 20)))
    signal_pipeline.preprocess_eeg_file(str(tmp_path / "a.edf"), "a")
    data, sfreq, names = sp.load_clean(signal_pipeline.clean_file_path("a"))
    assert names == sp.GRID_CHANNELS and sp.build_images("stft", data, sfreq)[1]["epochs_rejected"] == 0


def test_tid31_created_after_upload_and_tid32_separate(doctor):
    record = upload(doctor, make_edf(seconds=60)).json()
    assert [n.rsplit("_", 1)[1] for n in saved_files(record)] == ["stft.npz"]  # Background job
    first = images_of(record, doctor).json()
    assert first["epochs"] == 15 and first["from_saved"] is True and first["image"].startswith("data:image/png;base64,")
    assert first["settings"]["frequency_hz"] == [0.5, 45.0]
    cwt = images_of(record, doctor, method="cwt", epoch=14).json()
    assert cwt["epochs"] == 15 and cwt["image"] != first["image"]
    assert [n.rsplit("_", 1)[1] for n in saved_files(record)] == ["cwt.npz", "stft.npz"]
    assert images_of(record, doctor, epoch=15).status_code == 404


def test_tid33_grid():
    images = np.zeros((2, 19, 40, 30))
    images[:, CHANNELS.index("F4"), :10] = 1  # Low frequencies of F4, the first image of row two
    grid = sp.build_grid(images, [f"EEG {c}-REF" for c in CHANNELS])
    assert grid.shape == (2, 224, 224, 3)
    assert grid[0, 145, 37].mean() > 0.9 and grid[0, 80, 37].mean() < 0.1 and grid[0, 145, 112].mean() < 0.1


def test_tid33_missing_channel_is_named(doctor):
    channels = tuple("X1" if c == "F7" else c for c in CHANNELS)
    record = upload(doctor, make_edf(channels=channels)).json()
    res = images_of(record, doctor)
    assert res.status_code == 400 and "F7" in res.json()["detail"]
    saved = client.get("/eeg/records", headers=doctor).json()[0]
    assert saved["processing_status"] == "failed" and "F7" in saved["processing_error"]  # US-36 needs all 19


def approve(folder, **changes):
    """A model file with random weights. It checks the connection, not the accuracy."""
    import torch

    torch.manual_seed(changes.pop("seed", 0))
    torch.save(cnn.new_network().state_dict(), folder / "resnet18.pt")
    record = dict(version="test-1", approved=True, method="stft", metrics={"auc": {}},
                  sha256=hashlib.sha256((folder / "resnet18.pt").read_bytes()).hexdigest())
    (folder / "evaluation.json").write_text(json.dumps({**record, **changes}))


def test_tid34_no_model(doctor, tmp_path, monkeypatch):
    monkeypatch.setattr(cnn, "MODEL_DIR", tmp_path)
    record = upload(doctor, make_edf()).json()
    assert images_of(record, doctor).json()["cnn"] == {"available": False, "message": "Model not available"}


def test_tid34_only_approved_model(doctor, tmp_path, monkeypatch):
    pytest.importorskip("torch")
    monkeypatch.setattr(cnn, "MODEL_DIR", tmp_path)
    record = upload(doctor, make_edf()).json()
    for bad in (dict(approved=False), dict(metrics={}), dict(sha256="0")):
        approve(tmp_path, **bad)
        assert images_of(record, doctor).json()["cnn"]["available"] is False
    approve(tmp_path)
    result = images_of(record, doctor).json()["cnn"]
    assert result["available"] and 0 <= result["probability"] <= 1 and result["version"] == "test-1"
    assert images_of(record, doctor).json()["cnn"] == result
    approve(tmp_path, version="test-2", seed=5)  # US-35: a new model gives a new result
    newer = images_of(record, doctor).json()["cnn"]
    assert newer["version"] == "test-2" and newer["probability"] != result["probability"]


def test_tid35_reopen_recalculate_delete(doctor, monkeypatch):
    record = upload(doctor, make_edf(seconds=60)).json()
    images_of(record, doctor, method="cwt")
    start = time.perf_counter()
    assert images_of(record, doctor, method="cwt").json()["from_saved"] is True
    assert time.perf_counter() - start < 2
    monkeypatch.setattr(artifacts, "PIPELINE_VERSION", "test")
    assert images_of(record, doctor).json()["from_saved"] is False
    assert images_of(record, doctor).json()["from_saved"] is True
    source = Path("uploads/eeg_anonymized") / record["sanitized_filename"]
    source.write_bytes(source.read_bytes()[:-2] + b"\x01\x00")
    assert images_of(record, doctor).json()["from_saved"] is False
    client.delete(f"/eeg/subjects/{record['subject_id']}", headers=doctor, params={"confirm": True})
    assert saved_files(record) == []


def test_tid35_screening_follows_the_model_file(doctor, monkeypatch):
    from backend.ml import ml_routes

    record = upload(doctor, make_edf()).json()
    predict = lambda: client.post(f"/ml/records/{record['id']}/predict", headers=doctor).json()["screening_result"]
    runs = []
    original = ml_routes.run_screening
    monkeypatch.setattr(ml_routes, "run_screening", lambda r: runs.append(1) or original(r))
    predict()
    assert not runs
    monkeypatch.setattr(ml_routes, "model_checksum", lambda: "new")
    predict()
    assert runs


def test_images_follow_access_rules(admin, doctor):
    record = upload(doctor, make_edf()).json()
    assert images_of(record, approved(admin, "images-other@example.com")).status_code == 404
    assert client.get(f"/ml/records/{record['id']}/images").status_code == 401


def test_cnn_training_run(tmp_path, monkeypatch):
    pytest.importorskip("torch")
    from tests.test_training import recording
    from training import train_cnn

    monkeypatch.setattr(cnn, "MODEL_DIR", tmp_path / "model")
    data = tmp_path / "data"
    data.mkdir()
    for g, group in enumerate(("H", "MDD")):
        for s in range(1, 5):
            (data / f"{group} S{s} EC.edf").write_bytes(recording(10 * g + s, 4 + 2 * g))
    run = [str(data), "--out", str(tmp_path / "out"), "--folds", "2", "--rounds", "1", "--images", "2", "--no-pretrained"]
    record = train_cnn.main(run)
    assert set(record["comparison"]) == {"stft", "cwt"} and record["approved"] is False
    assert cnn.evaluation() is None  # Off until a person approves it
    path = cnn.MODEL_DIR / "evaluation.json"
    path.write_text(json.dumps({**record, "approved": True}))
    assert cnn.screen(lambda method: np.zeros((2, 224, 224, 3)))["available"] is True
    assert "| CWT |" in (tmp_path / "out" / "cnn_report.md").read_text()
    monkeypatch.setattr(train_cnn, "recording_grids", lambda *_: pytest.fail("A finished recording was calculated again"))
    assert train_cnn.main(run)["comparison"] == record["comparison"]  # A second run continues from the saved images

"""The training script on small synthetic recordings with the file names of the real dataset."""
import json

import joblib
import numpy as np
import pandas as pd
import pytest
from xgboost import XGBClassifier

from tests.helpers import CHANNELS, make_edf
from backend.ml.features import FEATURES, extract_features
from training.train_models import find_recordings, main


def recording(seed, alpha, gain=1.0, flat_end=0, names=CHANNELS, seconds=20, sfreq=256):
    """Noise plus a 10 Hz wave of the given size, as EDF."""
    header = make_edf(seconds, sfreq, channels=names)[: 256 * (len(names) + 1)]
    rng, t = np.random.default_rng(seed), np.arange(seconds * sfreq) / sfreq
    x = gain * (rng.normal(0, 5, (len(names), t.size)) + alpha * np.sin(2 * np.pi * 10 * t))
    if flat_end:
        x[:, -flat_end * sfreq:] = x[:, -flat_end * sfreq - 1][:, None]
    data = np.clip(x / 1000 * 32767, -32768, 32767).astype("<i2")
    return header + data.reshape(len(names), seconds, sfreq).transpose(1, 0, 2).tobytes()


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    folder = tmp_path_factory.mktemp("mumtaz")
    rng = np.random.default_rng(0)
    for g, (group, size) in enumerate((("H", 8), ("MDD", 4))):
        for s in range(1, 9):
            for c, condition in enumerate(("EC", "EO")):
                content = recording(1000 * g + 10 * s + c, size + rng.normal(0, 0.5))
                (folder / f"{group} S{s}  {condition}.edf").write_bytes(content)
    (folder / "H S1 TASK.edf").write_bytes(recording(1, 1))
    (folder / "MDD S9 EC.edf").write_bytes((folder / "MDD S8  EC.edf").read_bytes())
    (folder / "6921143_H S8 EO.edf").write_bytes((folder / "H S8  EO.edf").read_bytes())
    (folder / "MDD S10 EC.edf").write_bytes(recording(5, 4, names=CHANNELS[:10]))
    return folder


def test_files_labels_and_repeats(dataset):
    table, notes = find_recordings(dataset)
    assert len(table) == 33 and len(notes) == 2
    assert {"H_S1", "MDD_S1"} <= set(table.subject)
    assert set(table[table.subject.str.startswith("MDD")].label) == {1}
    assert set(table.condition) == {"EC", "EO"}


def test_features_ignore_gain_extra_channels_and_flat_end(tmp_path):
    def features(name, **kw):
        (tmp_path / name).write_bytes(recording(3, 6, **kw))
        return np.array(list(extract_features(tmp_path / name).values()))

    base = features("a.edf")
    assert len(base) == len(FEATURES) == 46 and np.isfinite(base).all()
    assert features("b.edf", gain=3) == pytest.approx(base, abs=0.01)
    extra = tuple(CHANNELS) + ("A2-A1", "23A-23R")
    assert np.isfinite(features("c.edf", names=extra)).all()
    assert features("d.edf", flat_end=5) == pytest.approx(base, abs=0.15)


def test_training_run(dataset, tmp_path):
    out = main([str(dataset), "--out", str(tmp_path / "out"), "--folds", "4", "--repeats", "1"])
    run = json.loads((out / "run.json").read_text())
    assert run["metrics"]["XGBoost"]["balanced_accuracy"]["value"] > 0.8
    assert run["metrics"]["Baseline"]["balanced_accuracy"]["value"] == 0.5
    assert any("Missing channels" in n for n in run["not_used"])
    x = pd.read_csv(out / "features.csv")[FEATURES].to_numpy()
    model = XGBClassifier()
    model.load_model(out / "xgboost_model.json")
    for p in (model.predict_proba(x), joblib.load(out / "svm_model.joblib").predict_proba(x)):
        assert p.shape == (len(x), 2) and ((p >= 0) & (p <= 1)).all()
    assert "Do not report" in (out / "report.md").read_text()
    assert (out / "confusion_matrix.png").stat().st_size > 5000


def test_random_labels_score_near_chance(tmp_path):
    """If people leaked between folds, this would be far above 50%."""
    for group in ("H", "MDD"):
        for s in range(1, 21):
            for c in ("EC", "EO"):
                seed = s + (100 if group == "MDD" else 0)
                size = np.random.default_rng(seed).uniform(2, 9)
                (tmp_path / f"{group} S{s} {c}.edf").write_bytes(recording(seed * 2 + (c == "EO"), size))
    out = main([str(tmp_path), "--out", str(tmp_path / "out"), "--repeats", "2"])
    value = json.loads((out / "run.json").read_text())["metrics"]["XGBoost"]["balanced_accuracy"]["value"]
    assert 0.25 < value < 0.75

"""TID36: both classifiers, their stored result and their recorded evaluation."""
import pytest

from backend.database import SessionLocal
from backend.governance.report_settings import active_template
from backend.ml import classifiers
from backend.ml.features import FEATURES, extract_features
from backend.models import EEGRecord, ReportTemplate
from backend.preprocessing.signal_pipeline import InvalidSignalError
from tests.helpers import client, make_edf, upload


@pytest.fixture(scope="module")
def features(tmp_path_factory):
    path = tmp_path_factory.mktemp("eeg") / "a.edf"
    path.write_bytes(make_edf())
    return extract_features(path)


def test_tid36_two_probabilities(features):
    result = classifiers.classify(features)
    assert set(result) == {"xgboost", "svm"}
    assert all(0 <= model["probability"] <= 1 for model in result.values())


@pytest.mark.parametrize("value", [None, float("nan")])
def test_tid36_incomplete_features_give_no_score(features, value):
    with pytest.raises(InvalidSignalError, match="parietal_beta_relative"):
        classifiers.classify({**features, "parietal_beta_relative": value})
    with pytest.raises(InvalidSignalError, match="No score"):
        classifiers.classify({k: v for k, v in features.items() if k != "parietal_beta_relative"})


def test_tid36_evaluation_is_recorded():
    record = classifiers.evaluation()
    assert record["features"] == FEATURES and record["people"] == {"mdd": 32, "healthy": 29}
    for score in classifiers.scores().values():
        assert 0.5 < score["low"] < score["value"] < score["high"] < 1


def test_tid36_swapped_model_is_refused(monkeypatch, tmp_path):
    for file in classifiers.MODEL_DIR.iterdir():
        (tmp_path / file.name).write_bytes(file.read_bytes())
    (tmp_path / "svm_model.joblib").write_bytes(b"other")
    monkeypatch.setattr(classifiers, "MODEL_DIR", tmp_path)
    classifiers._models.cache_clear()
    with pytest.raises(RuntimeError, match="svm_model"):
        classifiers._models()
    classifiers._models.cache_clear()


def test_tid36_saved_result_and_old_model(doctor):
    record_id = upload(doctor, make_edf()).json()["id"]
    url = f"/ml/records/{record_id}/predict"
    result = client.post(url, headers=doctor).json()["screening_result"]
    assert result["probabilities"]["mdd"] == pytest.approx(100 * result["models"]["xgboost"]["probability"], abs=0.01)
    with SessionLocal() as db:  # A screening from before checksums existed is calculated again
        db.get(EEGRecord, record_id).analysis_result = {"label": "old"}
        db.commit()
    assert client.post(url, headers=doctor).json()["screening_result"]["models"] == result["models"]


def test_label_of_the_removed_model_is_replaced():
    with SessionLocal() as db:
        active = active_template(db).id
        db.query(ReportTemplate).update({"is_active": False})
        db.add(ReportTemplate(name="Default", disclaimer="x", model_version="XGBoost v1.0", is_active=True))
        db.commit()
        assert active_template(db).model_version == "XGBoost + SVM v2.0"
        db.query(ReportTemplate).update({"is_active": False})
        db.get(ReportTemplate, active).is_active = True
        db.commit()

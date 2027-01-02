"""US-36: XGBoost and SVM, trained on the same features and the same subject split."""
import hashlib
import json
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
from xgboost import XGBClassifier

from backend.ml.features import FEATURES
from backend.preprocessing.signal_pipeline import InvalidSignalError

MODEL_DIR = Path(__file__).parent / "models"
FILES = {"xgboost": "xgboost_model.json", "svm": "svm_model.joblib"}


@lru_cache(maxsize=1)
def evaluation() -> dict:
    """Data, settings and scores recorded when the two models were trained."""
    return json.loads((MODEL_DIR / "evaluation.json").read_text(encoding="utf-8"))


def scores() -> dict:
    """Balanced accuracy on unseen people with its 95% interval, for the result page."""
    return {name: evaluation()["metrics"][key]["balanced_accuracy"] for name, key in (("xgboost", "XGBoost"), ("svm", "SVM"))}


@lru_cache(maxsize=1)
def checksum() -> str:
    """Changes when either model file changes, so saved screenings are calculated again."""
    content = b"".join((MODEL_DIR / name).read_bytes() for name in FILES.values())
    return hashlib.sha256(content).hexdigest()[:12]


@lru_cache(maxsize=1)
def _models() -> dict:
    record = evaluation()
    if record["features"] != FEATURES:
        raise RuntimeError("The models were trained with a different feature list.")
    for name in FILES.values():  # Also keeps joblib from opening a file that was swapped
        if hashlib.sha256((MODEL_DIR / name).read_bytes()).hexdigest() != record["sha256"][name]:
            raise RuntimeError(f"{name} does not belong to the recorded evaluation.")
    xgboost = XGBClassifier()
    xgboost.load_model(MODEL_DIR / FILES["xgboost"])
    return {"xgboost": xgboost, "svm": joblib.load(MODEL_DIR / FILES["svm"])}


def classify(features: dict[str, float]) -> dict:
    """The MDD probability (0 to 1) of each model. An incomplete feature set gives no score."""
    missing = [name for name in FEATURES if features.get(name) is None or not np.isfinite(features[name])]
    if missing:
        raise InvalidSignalError(f"No score: {len(missing)} features are missing ({', '.join(missing[:3])}).")
    x = np.array([[features[name] for name in FEATURES]])
    return {
        name: {"probability": round(float(model.predict_proba(x)[0, 1]), 4), "balanced_accuracy": scores()[name]}
        for name, model in _models().items()
    }

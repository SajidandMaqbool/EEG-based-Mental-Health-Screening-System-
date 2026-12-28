from pathlib import Path
import mne
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.signal import welch

ML_DIR = Path(__file__).parent
MODEL_PATH = ML_DIR / "xgb_eeg_model.json"

FEATURE_NAMES = [
    "delta_mean",
    "delta_std",
    "theta_mean",
    "theta_std",
    "alpha_mean",
    "alpha_std",
    "beta_mean",
    "beta_std",
    "gamma_mean",
    "gamma_std",
]

BANDS = {
    "delta": (0.5, 4),
    "theta": (4, 8),
    "alpha": (8, 13),
    "beta": (13, 30),
    "gamma": (30, 45),
}

_model = None


def _load_model():
    global _model
    if _model is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                "Model file missing! Put xgb_eeg_model.json in backend/ml/."
            )
        _model = xgb.XGBClassifier()
        _model.load_model(str(MODEL_PATH))
    return _model


def extract_band_powers(file_path: str) -> dict:
    raw = mne.io.read_raw_edf(file_path, preload=True, verbose=False)
    raw.resample(256, verbose=False)
    raw.filter(0.5, 45.0, fir_design="firwin", verbose=False)
    raw.notch_filter(50.0, verbose=False)

    data = raw.get_data()
    sfreq = raw.info["sfreq"]
    freqs, psd = welch(
        data, fs=sfreq, nperseg=min(int(sfreq * 2), data.shape[1]), axis=-1
    )

    features = {}
    for band_name, (low, high) in BANDS.items():
        mask = (freqs >= low) & (freqs <= high)
        band_power = np.mean(psd[:, mask], axis=1)
        features[f"{band_name}_mean"] = float(np.mean(band_power))
        features[f"{band_name}_std"] = float(np.std(band_power))
    return features


def predict_eeg_file(file_path: str) -> dict:
    model = _load_model()
    feats = extract_band_powers(file_path)

    X = pd.DataFrame([feats])[FEATURE_NAMES]
    pred = int(model.predict(X)[0])
    probs = model.predict_proba(X)[0]

    return {
        "prediction": pred,
        "label": "MDD (Depression Risk)" if pred == 1 else "Healthy Control",
        "confidence": round(float(probs[pred]) * 100, 2),
        "probabilities": {
            "healthy": round(float(probs[0]) * 100, 2),
            "mdd": round(float(probs[1]) * 100, 2),
        },
        "features": feats,
    }
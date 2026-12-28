from pathlib import Path
import mne
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.signal import butter, filtfilt, welch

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


def _bandpass_filter(data: np.ndarray, low: float, high: float, sfreq: float, order: int = 4) -> np.ndarray:
    nyq = 0.5 * sfreq
    b, a = butter(order, [low / nyq, high / nyq], btype="band")
    return filtfilt(b, a, data, axis=-1)


def extract_differential_entropy(data: np.ndarray, sfreq: float) -> dict:
    """
    US-22: Calculate Differential Entropy (DE) for each frequency sub-band
    using Gaussian assumption: DE = 0.5 * ln(2 * pi * e * variance)
    """
    de_features = {}
    for band_name, (low, high) in BANDS.items():
        band_signal = _bandpass_filter(data, low, high, sfreq)
        variance = np.var(band_signal, axis=1)
        # Avoid log(0) with small epsilon
        de_per_channel = 0.5 * np.log(2 * np.pi * np.e * np.maximum(variance, 1e-12))
        de_features[f"{band_name}_de_mean"] = round(float(np.mean(de_per_channel)), 4)
        de_features[f"{band_name}_de_std"] = round(float(np.std(de_per_channel)), 4)
    return de_features


def extract_band_powers(file_path: str) -> tuple[dict, dict]:
    raw = mne.io.read_raw_edf(file_path, preload=True, verbose=False)
    raw.resample(256, verbose=False)
    raw.filter(0.5, 45.0, fir_design="firwin", verbose=False)
    raw.notch_filter(50.0, verbose=False)

    data = raw.get_data()
    sfreq = raw.info["sfreq"]
    freqs, psd = welch(
        data, fs=sfreq, nperseg=min(int(sfreq * 2), data.shape[1]), axis=-1
    )

    psd_features = {}
    for band_name, (low, high) in BANDS.items():
        mask = (freqs >= low) & (freqs <= high)
        band_power = np.mean(psd[:, mask], axis=1)
        psd_features[f"{band_name}_mean"] = float(np.mean(band_power))
        psd_features[f"{band_name}_std"] = float(np.std(band_power))

    # US-22: Differential Entropy features
    de_features = extract_differential_entropy(data, sfreq)

    return psd_features, de_features


def predict_eeg_file(file_path: str) -> dict:
    model = _load_model()
    psd_feats, de_feats = extract_band_powers(file_path)

    # Existing XGBoost model uses strictly the 10 PSD features
    X = pd.DataFrame([psd_feats])[FEATURE_NAMES]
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
        "features": psd_feats,
        "differential_entropy": de_feats,
    }
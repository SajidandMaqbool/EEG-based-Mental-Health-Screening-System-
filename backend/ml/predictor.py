from pathlib import Path
import mne
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.signal import butter, coherence, sosfiltfilt, welch

from backend.preprocessing.signal_pipeline import clean_channel_name, read_raw, resample_and_filter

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

# Standard 10-20 homologous inter-hemispheric channel pairs (Left, Right)
INTERHEMISPHERIC_PAIRS = [
    ("FP1", "FP2"),
    ("F3", "F4"),
    ("F7", "F8"),
    ("C3", "C4"),
    ("T3", "T4"),
    ("T7", "T8"),
    ("P3", "P4"),
    ("T5", "T6"),
    ("P7", "P8"),
    ("O1", "O2"),
]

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
    sos = butter(order, [low / nyq, high / nyq], btype="band", output="sos")
    return sosfiltfilt(sos, data, axis=-1)


def extract_differential_entropy(data: np.ndarray, sfreq: float) -> dict:
    """
    US-22: Calculate Differential Entropy (DE) for each frequency sub-band
    using Gaussian assumption: DE = 0.5 * ln(2 * pi * e * variance)
    """
    de_features = {}
    for band_name, (low, high) in BANDS.items():
        band_signal = _bandpass_filter(data, low, high, sfreq)
        variance = np.var(band_signal, axis=1)
        de_per_channel = 0.5 * np.log(2 * np.pi * np.e * np.maximum(variance, 1e-12))
        de_features[f"{band_name}_de_mean"] = round(float(np.mean(de_per_channel)), 4)
        de_features[f"{band_name}_de_std"] = round(float(np.std(de_per_channel)), 4)
    return de_features


def extract_hjorth_parameters(data: np.ndarray) -> dict:
    """
    US-23: Extract time-domain Hjorth Parameters (Activity, Mobility, Complexity)
    for every EEG channel.
    """
    eps = 1e-12
    diff1 = np.diff(data, axis=1)
    diff2 = np.diff(diff1, axis=1)

    var_zero = np.maximum(np.var(data, axis=1), eps)
    var_d1 = np.maximum(np.var(diff1, axis=1), eps)
    var_d2 = np.maximum(np.var(diff2, axis=1), eps)

    activity = var_zero
    mobility = np.sqrt(var_d1 / var_zero)
    complexity = np.sqrt(var_d2 / var_d1) / np.maximum(mobility, eps)

    return {
        "activity_mean": float(np.mean(activity)),
        "activity_std": float(np.std(activity)),
        "mobility_mean": round(float(np.mean(mobility)), 4),
        "mobility_std": round(float(np.std(mobility)), 4),
        "complexity_mean": round(float(np.mean(complexity)), 4),
        "complexity_std": round(float(np.std(complexity)), 4),
        "channel_count": int(data.shape[0]),
        "per_channel": {
            "activity": [float(v) for v in activity],
            "mobility": [round(float(v), 4) for v in mobility],
            "complexity": [round(float(v), 4) for v in complexity],
        },
    }


def extract_frontal_alpha_asymmetry(psd: np.ndarray, freqs: np.ndarray, ch_names: list[str]) -> dict:
    """
    US-24: Calculate Frontal Alpha Asymmetry (FAA) for F3/F4 and F7/F8 pairs:
    FAA = ln(Right_Alpha_Power) - ln(Left_Alpha_Power)
    """
    eps = 1e-12
    alpha_mask = (freqs >= 8.0) & (freqs <= 13.0)
    alpha_power = np.mean(psd[:, alpha_mask], axis=1)

    ch_map = {clean_channel_name(ch): idx for idx, ch in enumerate(ch_names)}

    pairs = [("F3", "F4"), ("F7", "F8")]
    pair_scores = {}
    valid_scores = []

    for left_ch, right_ch in pairs:
        if left_ch in ch_map and right_ch in ch_map:
            p_left = max(float(alpha_power[ch_map[left_ch]]), eps)
            p_right = max(float(alpha_power[ch_map[right_ch]]), eps)
            faa_val = float(np.log(p_right) - np.log(p_left))
            pair_scores[f"{left_ch}_{right_ch}"] = round(faa_val, 4)
            valid_scores.append(faa_val)
        else:
            pair_scores[f"{left_ch}_{right_ch}"] = None

    mean_faa = round(float(np.mean(valid_scores)), 4) if valid_scores else None
    if mean_faa is None:
        interpretation = "Frontal electrode pairs (F3/F4, F7/F8) not found"
    elif mean_faa < -0.05:
        interpretation = "Negative Asymmetry (Left frontal hypoactivity risk)"
    elif mean_faa > 0.05:
        interpretation = "Positive Asymmetry (Higher right frontal alpha)"
    else:
        interpretation = "Balanced Frontal Alpha Activity"

    return {
        "F3_F4": pair_scores["F3_F4"],
        "F7_F8": pair_scores["F7_F8"],
        "mean_faa": mean_faa,
        "interpretation": interpretation,
    }


def extract_spectral_coherence(data: np.ndarray, sfreq: float, ch_names: list[str]) -> dict:
    """
    US-25: Calculate magnitude-squared spectral coherence Cxy(f) between
    left and right brain hemisphere electrode pairs across all frequency bands.
    """
    ch_map = {clean_channel_name(ch): idx for idx, ch in enumerate(ch_names)}
    matched_pairs = []

    for left_ch, right_ch in INTERHEMISPHERIC_PAIRS:
        if left_ch in ch_map and right_ch in ch_map:
            matched_pairs.append((left_ch, right_ch, ch_map[left_ch], ch_map[right_ch]))

    nperseg = min(int(sfreq * 2), data.shape[1])
    band_values = {band: [] for band in BANDS}
    pair_matrix = {}

    for left_name, right_name, idx_l, idx_r in matched_pairs:
        freqs, cxy = coherence(data[idx_l], data[idx_r], fs=sfreq, nperseg=nperseg)
        cxy = np.nan_to_num(cxy, nan=0.0, posinf=0.0, neginf=0.0)
        pair_key = f"{left_name}_{right_name}"
        pair_matrix[pair_key] = {}

        for band_name, (low, high) in BANDS.items():
            mask = (freqs >= low) & (freqs <= high)
            if np.any(mask):
                val = float(np.mean(cxy[mask]))
            else:
                val = 0.0
            band_values[band_name].append(val)
            pair_matrix[pair_key][band_name] = round(val, 4)

    band_means = {}
    all_band_scores = []
    for band_name in BANDS:
        vals = band_values[band_name]
        mean_val = round(float(np.mean(vals)), 4) if vals else None
        band_means[band_name] = mean_val
        if mean_val is not None:
            all_band_scores.append(mean_val)

    overall_coherence = round(float(np.mean(all_band_scores)), 4) if all_band_scores else None
    if overall_coherence is None:
        interpretation = "Insufficient channel pairs for coherence calculation"
    elif overall_coherence < 0.35:
        interpretation = "Low Inter-Hemispheric Connectivity (Potential disruption)"
    elif overall_coherence < 0.65:
        interpretation = "Moderate Inter-Hemispheric Synchronization"
    else:
        interpretation = "Strong Inter-Hemispheric Synchronization"

    return {
        "pair_count": len(matched_pairs),
        "pairs": [f"{l}-{r}" for l, r, _, _ in matched_pairs],
        "bands": band_means,
        "overall_coherence": overall_coherence,
        "interpretation": interpretation,
        "matrix": pair_matrix,
    }


def _band_powers(psd: np.ndarray, freqs: np.ndarray) -> dict[str, np.ndarray]:
    return {
        band: np.mean(psd[:, (freqs >= low) & (freqs <= high)], axis=1)
        for band, (low, high) in BANDS.items()
    }


def _welch(data: np.ndarray, sfreq: float) -> tuple[np.ndarray, np.ndarray]:
    return welch(data, fs=sfreq, nperseg=min(int(sfreq * 2), data.shape[1]), axis=-1)


def extract_model_features(file_path: str) -> dict:
    """
    The 10 absolute PSD features for XGBoost, in V^2/Hz.

    The model was trained on filtered data WITHOUT ICA or channel repair, so its input
    must keep exactly this recipe. Change it only together with retraining the model.
    """
    raw = resample_and_filter(read_raw(file_path))
    freqs, psd = _welch(raw.get_data(), raw.info["sfreq"])
    features = {}
    for band, power in _band_powers(psd, freqs).items():
        features[f"{band}_mean"] = float(np.mean(power))
        features[f"{band}_std"] = float(np.std(power))
    return features


def extract_psd_table(psd: np.ndarray, freqs: np.ndarray) -> list[dict]:
    """US-21: absolute (uV^2) and relative (%) power per band, integrated over the PSD."""
    step = float(freqs[1] - freqs[0])
    absolute = {
        band: float(np.mean(np.sum(psd[:, (freqs >= low) & (freqs < high)], axis=1)) * step)
        for band, (low, high) in BANDS.items()
    }
    total = max(sum(absolute.values()), 1e-12)
    return [
        {
            "band": band,
            "range_hz": f"{BANDS[band][0]}-{BANDS[band][1]}",
            "absolute_uv2": round(power, 4),
            "relative_percent": round(100 * power / total, 2),
        }
        for band, power in absolute.items()
    ]


def extract_biomarkers(clean_path: str) -> dict:
    """US-21 to US-25 biomarkers from the ICA-cleaned recording, in microvolts."""
    raw = mne.io.read_raw_fif(clean_path, preload=True, verbose=False)
    data = raw.get_data(picks="eeg") * 1e6
    sfreq = raw.info["sfreq"]
    ch_names = [raw.ch_names[i] for i in mne.pick_types(raw.info, eeg=True)]
    freqs, psd = _welch(data, sfreq)
    hjorth = extract_hjorth_parameters(data)
    hjorth["per_channel"]["channels"] = ch_names
    return {
        "psd_table": extract_psd_table(psd, freqs),
        "differential_entropy": extract_differential_entropy(data, sfreq),
        "hjorth_parameters": hjorth,
        "frontal_alpha_asymmetry": extract_frontal_alpha_asymmetry(psd, freqs, ch_names),
        "spectral_coherence": extract_spectral_coherence(data, sfreq, ch_names),
    }


def predict_eeg_file(file_path: str, clean_path: str) -> dict:
    model = _load_model()
    features = extract_model_features(file_path)
    X = pd.DataFrame([features])[FEATURE_NAMES]
    probs = model.predict_proba(X)[0]
    pred = int(np.argmax(probs))
    return {
        "prediction": pred,
        "label": "MDD (Depression Risk)" if pred == 1 else "Healthy Control",
        "confidence": round(float(probs[pred]) * 100, 2),
        "probabilities": {
            "healthy": round(float(probs[0]) * 100, 2),
            "mdd": round(float(probs[1]) * 100, 2),
        },
        "features": features,
        **extract_biomarkers(clean_path),
    }

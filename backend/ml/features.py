"""The 46 model features (US-36). Training and screening must both use this file.

Every feature is a ratio or a log-ratio, so it does not depend on the amplifier gain.
"""
import numpy as np
from scipy.signal import coherence, welch

from backend.preprocessing.signal_pipeline import InvalidSignalError, clean_channel_name, read_raw, resample_and_filter

BANDS = {
    "delta": (0.5, 4),
    "theta": (4, 8),
    "alpha": (8, 13),
    "beta": (13, 30),
    "gamma": (30, 45),
}

CHANNELS = "FP1 FP2 F7 F3 FZ F4 F8 T3 C3 CZ C4 T4 T5 P3 PZ P4 T6 O1 O2".split()
NEW_NAMES = {"T7": "T3", "T8": "T4", "P7": "T5", "P8": "T6"}  # 10-10 names of the same positions
REGIONS = {
    "frontal": ["FP1", "FP2", "F7", "F3", "FZ", "F4", "F8"],
    "central": ["C3", "CZ", "C4"],
    "temporal": ["T3", "T4", "T5", "T6"],
    "parietal": ["P3", "PZ", "P4"],
    "occipital": ["O1", "O2"],
}
PAIRS = [("F3", "F4"), ("F7", "F8"), ("C3", "C4"), ("T3", "T4"), ("P3", "P4"), ("O1", "O2")]
FEATURES = (
    [f"{region}_{band}_relative" for region in REGIONS for band in BANDS]
    + [f"alpha_asymmetry_{left}_{right}" for left, right in PAIRS]
    + [f"{region}_{name}" for region in REGIONS for name in ("mobility", "complexity")]
    + [f"coherence_{band}" for band in BANDS]
)


def _welch(data: np.ndarray, sfreq: float) -> tuple[np.ndarray, np.ndarray]:
    return welch(data, fs=sfreq, nperseg=min(int(sfreq * 2), data.shape[1]), axis=-1)


def load_signal(path) -> tuple[np.ndarray, float]:
    """The 19 EEG channels in a fixed order, filtered, in microvolts."""
    raw = read_raw(path)
    found = {}
    for name in raw.ch_names:
        clean = clean_channel_name(name)
        found.setdefault(NEW_NAMES.get(clean, clean), name)
    missing = [name for name in CHANNELS if name not in found]
    if missing:
        raise InvalidSignalError(f"Missing channels: {', '.join(missing)}")
    raw.pick([found[name] for name in CHANNELS])
    # Some files end with a constant section that holds no EEG
    moving = np.flatnonzero(np.any(np.diff(raw.get_data(), axis=1) != 0, axis=0))
    if moving.size == 0:
        raise InvalidSignalError("Flat recording")
    raw.crop(tmax=float(raw.times[moving[-1]]))
    resample_and_filter(raw)
    return raw.get_data() * 1e6, float(raw.info["sfreq"])


def extract_features(path) -> dict[str, float]:
    data, sfreq = load_signal(path)
    rows = {name: CHANNELS.index(name) for name in CHANNELS}
    freqs, psd = _welch(data, sfreq)
    power = {b: psd[:, (freqs >= lo) & (freqs < hi)].sum(axis=1) for b, (lo, hi) in BANDS.items()}
    total = np.maximum(sum(power.values()), 1e-12)
    d1 = np.diff(data, axis=1)
    d2 = np.diff(d1, axis=1)
    v0, v1, v2 = (np.maximum(np.var(x, axis=1), 1e-12) for x in (data, d1, d2))
    mobility = np.sqrt(v1 / v0)
    hjorth = {"mobility": mobility, "complexity": np.sqrt(v2 / v1) / mobility}

    out = {}
    for region, names in REGIONS.items():
        index = [rows[name] for name in names]
        for band in BANDS:
            out[f"{region}_{band}_relative"] = float(np.mean(power[band][index] / total[index]))
        for name, values in hjorth.items():
            out[f"{region}_{name}"] = float(np.mean(values[index]))
    for left, right in PAIRS:
        ratio = np.maximum(power["alpha"][rows[right]], 1e-12) / np.maximum(power["alpha"][rows[left]], 1e-12)
        out[f"alpha_asymmetry_{left}_{right}"] = float(np.log(ratio))
    spectra = [coherence(data[rows[a]], data[rows[b]], fs=sfreq, nperseg=int(sfreq * 2)) for a, b in PAIRS]
    for band, (lo, hi) in BANDS.items():
        out[f"coherence_{band}"] = float(np.mean([np.nan_to_num(c)[(f >= lo) & (f < hi)].mean() for f, c in spectra]))
    return {name: out[name] for name in FEATURES}

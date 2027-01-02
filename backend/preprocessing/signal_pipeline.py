"""US-16 to US-20: MNE-Python preprocessing pipeline."""
from pathlib import Path
from typing import Any, Dict

import mne
import numpy as np

PREPROCESSED_DIR = Path("uploads/eeg_preprocessed")
PREPROCESSED_DIR.mkdir(parents=True, exist_ok=True)

TARGET_SFREQ = 256.0
PIPELINE_VERSION = "1"  # Raise it when the cleaning changes, so that saved images are made again
REFERENCE_SUFFIXES = {"REF", "LE", "RE", "AR", "AVG", "A1", "A2", "M1", "M2"}
FLAT_VARIANCE_UV2 = 0.01  # Below 0.1 µV RMS a channel carries no EEG


class InvalidSignalError(ValueError):
    """The recording cannot be analysed. The message is safe to show to users."""


def clean_channel_name(name: str) -> str:
    """'EEG Fp1-REF' -> 'FP1'. Bipolar names such as 'F3-C3' are left alone."""
    cleaned = name.upper().strip()
    if cleaned.startswith("EEG"):
        cleaned = cleaned[3:].lstrip(" -_")
    cleaned = cleaned.rstrip(".")
    base, separator, suffix = cleaned.rpartition("-")
    return base.strip() if separator and suffix.strip() in REFERENCE_SUFFIXES else cleaned


def read_raw(file_path: str | Path) -> mne.io.BaseRaw:
    ext = Path(file_path).suffix.lower()
    readers = {".edf": mne.io.read_raw_edf, ".bdf": mne.io.read_raw_bdf}
    if ext not in readers:
        raise InvalidSignalError(
            f"Signal analysis needs an .edf or .bdf file. {ext} files have no sampling rate."
        )
    try:
        return readers[ext](str(file_path), preload=True, verbose=False)
    except Exception as exc:
        raise InvalidSignalError("Corrupted EEG file: the signal could not be read.") from exc


def resample_and_filter(raw: mne.io.BaseRaw) -> mne.io.BaseRaw:
    """US-16 (256 Hz), US-17 (0.5-45 Hz) and US-18 (50 Hz notch)."""
    if raw.info["sfreq"] < 100:
        raise InvalidSignalError("Sampling rate is too low for 0.5-45 Hz analysis (minimum 100 Hz).")
    if raw.n_times / raw.info["sfreq"] < 4:
        raise InvalidSignalError("Recording is too short. At least 4 seconds are needed.")
    if abs(raw.info["sfreq"] - TARGET_SFREQ) > 0.01:
        raw.resample(TARGET_SFREQ, verbose=False)
    raw.filter(0.5, 45.0, fir_design="firwin", verbose=False)
    raw.notch_filter(50.0, verbose=False)
    return raw


def check_signal_health(raw: mne.io.BaseRaw) -> None:
    """US-13: rejects recordings that are mostly flat-line."""
    data = raw.get_data(picks="eeg") * 1e6
    if not np.isfinite(data).all():
        raise InvalidSignalError("Corrupted signal: invalid sample values detected.")
    flat = int(np.sum(np.var(data, axis=1) < FLAT_VARIANCE_UV2))
    if flat >= max(1, data.shape[0] / 2):
        raise InvalidSignalError(
            f"Flat-line signal detected on {flat} of {data.shape[0]} channels. Please re-record."
        )


def _apply_montage(raw: mne.io.BaseRaw) -> set[str]:
    """Maps channel names onto the 10-20 system. Returns channels with a known position."""
    montage = mne.channels.make_standard_montage("colin27_1020")
    official = {name.upper(): name for name in montage.ch_names}
    mapping, used = {}, set()
    for name in raw.ch_names:
        target = official.get(clean_channel_name(name))
        if target and target not in used:
            mapping[name] = target
            used.add(target)
    raw.rename_channels(mapping)
    raw.set_montage(montage, on_missing="ignore", verbose=False)
    return used


def _repair_bad_channels(raw: mne.io.BaseRaw, positioned: set[str]) -> tuple[list[str], list[str]]:
    """US-20: returns (interpolated, could not be repaired)."""
    names = [raw.ch_names[i] for i in mne.pick_types(raw.info, eeg=True)]
    if len(names) < 4:
        return [], []
    variances = np.var(raw.get_data(picks="eeg") * 1e6, axis=1)
    log_var = np.log10(np.maximum(variances, 1e-6))
    median = np.median(log_var)
    spread = max(float(np.median(np.abs(log_var - median))), 0.05)
    scores = 0.6745 * (log_var - median) / spread
    bads = [
        name for name, score, var in zip(names, scores, variances)
        if abs(score) > 5.0 or var < FLAT_VARIANCE_UV2
    ]
    repairable = [name for name in bads if name in positioned]
    if not repairable or len(positioned) - len(repairable) < 4 or len(bads) >= len(names) / 2:
        return [], bads
    unrepaired = [name for name in bads if name not in positioned]
    # Channels without a position cannot take part in spherical splines
    exclude = [name for name in names if name not in positioned]
    raw.info["bads"] = repairable
    raw.interpolate_bads(reset_bads=True, exclude=exclude, verbose=False)
    return repairable, unrepaired


def _remove_artifacts(raw: mne.io.BaseRaw, interpolated: int, unrepaired: list[str]) -> tuple[int, str]:
    """US-19: finds eye and muscle components with ICA. Returns (removed count, status)."""
    picks = [i for i in mne.pick_types(raw.info, eeg=True) if raw.ch_names[i] not in unrepaired]
    n_components = min(15, len(picks) - 1 - interpolated)
    if n_components < 3:
        return 0, "skipped: not enough channels"
    try:
        # ICA is more stable when fitted on data high-passed at 1 Hz
        fit_raw = raw.copy().filter(1.0, None, verbose=False)
        ica = mne.preprocessing.ICA(
            n_components=n_components, random_state=42, max_iter=500, verbose=False
        )
        ica.fit(fit_raw, picks=picks, verbose=False)

        excluded: list[int] = []
        frontal = [name for name in ("Fp1", "Fp2") if name in raw.ch_names and name not in unrepaired]
        if frontal:
            eye, _ = ica.find_bads_eog(fit_raw, ch_name=frontal, verbose=False)
            excluded += [int(i) for i in eye]
        try:
            muscle, _ = ica.find_bads_muscle(fit_raw, verbose=False)
            excluded += [int(i) for i in muscle]
        except (RuntimeError, ValueError):
            pass  # Needs electrode positions
        sources = ica.get_sources(fit_raw).get_data()
        kurtosis = np.mean(sources**4, axis=1) / np.maximum(np.var(sources, axis=1) ** 2, 1e-12)
        excluded += [int(i) for i in np.argsort(kurtosis)[::-1] if kurtosis[i] > 12.0]

        # Never remove more than a third of the components
        excluded = list(dict.fromkeys(excluded))[: max(1, n_components // 3)]
        if excluded:
            ica.exclude = excluded
            ica.apply(raw, verbose=False)
        return len(excluded), "completed"
    except Exception as exc:
        return 0, f"skipped: {type(exc).__name__}"


def clean_file_path(output_stem: str) -> Path:
    return PREPROCESSED_DIR / f"{output_stem}_eeg.fif"


def preprocess_eeg_file(file_path_str: str, output_stem: str) -> Dict[str, Any]:
    """Runs US-16 to US-20 and saves the cleaned waveform as a .fif file."""
    raw = read_raw(file_path_str)
    original_sfreq = float(raw.info["sfreq"])
    check_signal_health(raw)
    resample_and_filter(raw)
    positioned = _apply_montage(raw)
    interpolated, unrepaired = _repair_bad_channels(raw, positioned)
    removed, ica_status = _remove_artifacts(raw, len(interpolated), unrepaired)

    # US-16: integrity check before anything downstream uses the file
    if abs(raw.info["sfreq"] - TARGET_SFREQ) > 0.01 or not np.isfinite(raw.get_data()).all():
        raise InvalidSignalError("Preprocessing produced an invalid signal.")

    raw.anonymize(verbose=False)
    raw.save(str(clean_file_path(output_stem)), overwrite=True, verbose=False)
    return {
        "success": True,
        "original_sampling_rate_hz": original_sfreq,
        "sampling_rate_hz": float(raw.info["sfreq"]),
        "duration_sec": round(raw.n_times / raw.info["sfreq"], 1),
        "channel_count": len(raw.ch_names),
        "bandpass_hz": "0.5-45",
        "notch_hz": 50.0,
        "bad_channels_interpolated": interpolated,
        "bad_channels_unrepaired": unrepaired,
        "ica_components_excluded": removed,
        "ica_status": ica_status,
    }

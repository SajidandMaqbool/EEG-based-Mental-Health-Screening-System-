"""US-31 to US-33: time-frequency images of the cleaned EEG.

data is an array (channels, samples) in microvolts. Images are arrays
(epochs, channels, frequencies, times) with values from 0 to 1. The result is
always the same for the same input.
"""
import mne
import numpy as np
from PIL import Image
from scipy.signal import stft

from backend.preprocessing.signal_pipeline import InvalidSignalError, clean_channel_name

METHODS = ("stft", "cwt")
SETTINGS = {
    "epoch_seconds": 4,
    "frequency_hz": [0.5, 45.0],
    "frequency_step_hz": 0.5,
    "reject_above_uv": 200.0,  # Larger values are movement, not EEG
    "reject_channels": "channels of the image grid",
    "stft": {"window": "hann", "window_seconds": 2, "overlap": 0.875},
    "cwt": {"wavelet": "morlet", "cycles": "half the frequency, at least 1", "time_step_samples": 32},
    "range_db": 40.0,
    "scaling": "decibels, top 40 dB of each image scaled to 0-1",
}
IMAGE_SIZE = 224
# US-33: frontal and temporal channels, placed in a 3 x 3 grid row by row
GRID_CHANNELS = ["F7", "F3", "FZ", "F4", "F8", "T3", "T4", "T5", "T6"]
NEW_NAMES = {"T7": "T3", "T8": "T4", "P7": "T5", "P8": "T6"}  # 10-10 names of the same positions


def standard_name(name: str) -> str:
    clean = clean_channel_name(name)
    return NEW_NAMES.get(clean, clean)


def check_channels(names: list[str]) -> None:
    missing = [name for name in GRID_CHANNELS if name not in names]
    if missing:
        raise InvalidSignalError(f"The image grid needs these missing channels: {', '.join(missing)}")


def load_clean(path) -> tuple[np.ndarray, float, list[str]]:
    """Only the grid channels. Noise on a channel that is not in the image must not reject a section."""
    raw = mne.io.read_raw_fif(path, preload=True, verbose=False)
    found = {}
    for name in raw.ch_names:
        found.setdefault(standard_name(name), name)
    check_channels(list(found))
    data = raw.get_data(picks=[found[name] for name in GRID_CHANNELS]) * 1e6
    return data, float(raw.info["sfreq"]), list(GRID_CHANNELS)


def split_epochs(data: np.ndarray, sfreq: float) -> np.ndarray:
    """4-second parts without overlap: (epochs, channels, samples). A shorter rest is dropped."""
    size = int(SETTINGS["epoch_seconds"] * sfreq)
    count = data.shape[1] // size
    return data[:, : count * size].reshape(len(data), count, size).transpose(1, 0, 2)


def keep_clean(epochs: np.ndarray) -> np.ndarray:
    good = np.abs(epochs).max(axis=(1, 2)) <= SETTINGS["reject_above_uv"] if len(epochs) else np.array([], bool)
    if not good.any():
        raise InvalidSignalError("No clean 4-second section was found in this recording.")
    return epochs[good]


def _scale(power: np.ndarray) -> np.ndarray:
    decibels = 10 * np.log10(power + 1e-12)
    high = decibels.max(axis=(2, 3), keepdims=True)
    return np.clip(1 + (decibels - high) / SETTINGS["range_db"], 0, 1).astype(np.float32)


def build_stft(epochs: np.ndarray, sfreq: float) -> np.ndarray:
    """US-31: Short-Time Fourier Transform."""
    window = int(SETTINGS["stft"]["window_seconds"] * sfreq)
    low, high = SETTINGS["frequency_hz"]
    power = []
    for epoch in epochs:  # One at a time keeps memory low for long recordings
        freqs, _, values = stft(
            epoch, sfreq, window=SETTINGS["stft"]["window"], nperseg=window, noverlap=int(window * SETTINGS["stft"]["overlap"])
        )
        power.append(np.abs(values[:, (freqs >= low) & (freqs <= high)]) ** 2)
    return _scale(np.array(power))


def build_cwt(epochs: np.ndarray, sfreq: float) -> np.ndarray:
    """US-32: Morlet wavelets on the same epochs, channels and frequencies as the STFT."""
    freqs = frequencies()
    cycles = np.maximum(freqs / 2, 1)
    step = SETTINGS["cwt"]["time_step_samples"]
    power = [
        mne.time_frequency.tfr_array_morlet(e[None], sfreq, freqs, n_cycles=cycles, output="power", decim=step, verbose=False)[0]
        for e in epochs
    ]
    return _scale(np.array(power))


def frequencies() -> np.ndarray:
    (low, high), step = SETTINGS["frequency_hz"], SETTINGS["frequency_step_hz"]
    return np.arange(low, high + step / 2, step)


BUILDERS = {"stft": build_stft, "cwt": build_cwt}


def build_images(method: str, data: np.ndarray, sfreq: float) -> tuple[np.ndarray, dict]:
    """Returns the images and a record of how they were made."""
    epochs = split_epochs(data, sfreq)
    clean = keep_clean(epochs)
    images = BUILDERS[method](clean, sfreq)
    return images, {
        "method": method, **SETTINGS[method],
        **{k: v for k, v in SETTINGS.items() if k not in METHODS},
        "epochs": len(clean), "epochs_rejected": len(epochs) - len(clean),
    }


def build_grid(images: np.ndarray, channel_names: list[str]) -> np.ndarray:
    """US-33: one 224 x 224 x 3 image for each epoch. Low frequencies are at the bottom."""
    names = [standard_name(name) for name in channel_names]
    check_channels(names)
    tiles = images[:, [names.index(name) for name in GRID_CHANNELS], ::-1]
    grids = []
    for epoch in tiles:
        grid = np.block([[epoch[row * 3 + col] for col in range(3)] for row in range(3)]).astype(np.float32)
        grids.append(np.asarray(Image.fromarray(grid).resize((IMAGE_SIZE, IMAGE_SIZE), Image.Resampling.BILINEAR)))
    return np.repeat(np.clip(np.array(grids), 0, 1)[..., None], 3, axis=-1)

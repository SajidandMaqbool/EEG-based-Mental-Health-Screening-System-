"""US-35: saves the images of each recording, so that a case reopens without waiting."""
import hashlib
import json
from pathlib import Path

import numpy as np

from backend import storage
from backend.ml import cnn
from backend.ml.spectrograms import METHODS, SETTINGS, build_grid, build_images, load_clean
from backend.preprocessing.signal_pipeline import PIPELINE_VERSION

ARTIFACT_DIR = Path("uploads/eeg_artifacts")


def _path(stem: str, method: str) -> Path:
    return ARTIFACT_DIR / f"{stem}_{method}.npz"


def _paths(stem: str) -> list[Path]:
    return [_path(stem, method) for method in METHODS] + [ARTIFACT_DIR / f"{stem}_cnn.json"]


def recording_key(source: Path) -> str:
    """Changes when the recording, the cleaning or the image settings change."""
    digest = hashlib.sha256(source.read_bytes())
    digest.update(json.dumps([PIPELINE_VERSION, SETTINGS], sort_keys=True).encode())
    return digest.hexdigest()


def get_images(source: Path, clean: Path, method: str, key: str | None = None) -> tuple[np.ndarray, list[str], dict, bool]:
    """Returns images, channel names, settings, and whether they were already saved."""
    key = key or recording_key(source)
    path = _path(source.stem, method)
    if storage.ensure_local(path):
        with np.load(path) as saved:
            info = json.loads(str(saved["info"]))
            if info["key"] == key:
                return saved["images"].astype(np.float32), info["channels"], info["settings"], True
    data, sfreq, names = load_clean(clean)
    images, settings = build_images(method, data, sfreq)
    info = json.dumps({"key": key, "channels": names, "settings": settings})
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp.npz")
    np.savez_compressed(temporary, images=images.astype(np.float16), info=info)
    temporary.replace(path)  # A half-written file is never read
    storage.save(path)
    return images, names, settings, False


def get_cnn_result(source: Path, clean: Path, key: str | None = None) -> dict:
    """US-34 result, calculated again when the recording, pipeline or model changes."""
    key = f"{key or recording_key(source)} {cnn.version()}"
    path = ARTIFACT_DIR / f"{source.stem}_cnn.json"
    if storage.ensure_local(path):
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["key"] == key:
            return saved["result"]

    def grids_for(method):
        images, names, _, _ = get_images(source, clean, method)
        return build_grid(images, names)

    result = cnn.screen(grids_for)
    if result["available"]:
        path.write_text(json.dumps({"key": key, "result": result}), encoding="utf-8")
        storage.save(path)
    return result


def delete_artifacts(stem: str) -> None:
    for path in _paths(stem):
        storage.delete(path)

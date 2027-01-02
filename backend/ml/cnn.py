"""US-34: ResNet18 on the image grids.

A model is used only when backend/ml/cnn_model/evaluation.json records its evaluation
and a person has set "approved" to true. training/train_cnn.py writes both files.
"""
import hashlib
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

MODEL_DIR = Path(__file__).parent / "cnn_model"
NOT_AVAILABLE = {"available": False, "message": "Model not available"}
# Scaling of the ImageNet pictures that ResNet18 was first trained on
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


def evaluation() -> dict | None:
    """The record of an approved model, or None."""
    path, weights = MODEL_DIR / "evaluation.json", MODEL_DIR / "resnet18.pt"
    if not path.exists() or not weights.exists():
        return None
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None
    if record.get("approved") is not True or not record.get("metrics"):
        return None
    # The evaluation must belong to exactly this file
    return record if _checksum(weights, weights.stat().st_mtime_ns) == record.get("sha256") else None


@lru_cache(maxsize=2)
def _checksum(path: Path, _modified: int) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def version() -> str:
    record = evaluation()
    return f"{record['version']} {record['sha256'][:12]}" if record else "none"


def new_network(pretrained: bool = False):
    import torch
    from torchvision.models import ResNet18_Weights, resnet18

    network = resnet18(weights=ResNet18_Weights.DEFAULT if pretrained else None)
    network.fc = torch.nn.Linear(network.fc.in_features, 1)
    return network


def to_tensor(grids: np.ndarray):
    import torch

    scaled = (np.asarray(grids, np.float32) - np.array(MEAN, np.float32)) / np.array(STD, np.float32)
    return torch.from_numpy(scaled.transpose(0, 3, 1, 2))


@lru_cache(maxsize=1)
def _network(_sha256: str):
    import torch

    network = new_network()
    network.load_state_dict(torch.load(MODEL_DIR / "resnet18.pt", map_location="cpu", weights_only=True))
    return network.eval()


def predict_epochs(grids: np.ndarray, sha256: str) -> np.ndarray:
    import torch

    network = _network(sha256)
    with torch.inference_mode():
        return np.concatenate([
            torch.sigmoid(network(to_tensor(grids[i : i + 16]))).numpy().ravel() for i in range(0, len(grids), 16)
        ])


def screen(grids_for) -> dict:
    """grids_for(method) returns the image grids. Called only if a model is approved."""
    record = evaluation()
    if not record:
        return dict(NOT_AVAILABLE)
    try:
        scores = predict_epochs(grids_for(record["method"]), record["sha256"])
    except ImportError:  # PyTorch is optional, see requirements-cnn.txt
        return dict(NOT_AVAILABLE)
    return {"available": True, "probability": round(float(scores.mean()), 4), "epochs": len(scores), "version": record["version"]}

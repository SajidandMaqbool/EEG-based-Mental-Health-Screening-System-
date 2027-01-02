import base64
import io
from typing import Literal

import matplotlib
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, status
from PIL import Image
from sqlalchemy.orm import Session

from backend import storage
from backend.access import can_modify_record, get_record_or_404, require_analyst
from backend.database import get_db
from backend.governance.report_settings import model_checksum, report_stamp
from backend.ml.artifacts import get_cnn_result, get_images, recording_key
from backend.ml.screening import (
    output_path,
    run_preprocessing,
    run_screening,
    save_screening,
    source_path,
)
from backend.ml.spectrograms import GRID_CHANNELS, build_grid
from backend.models import User
from backend.preprocessing.signal_pipeline import InvalidSignalError

router = APIRouter(prefix="/ml", tags=["ML Screening & Biomarkers (US-21 to US-35)"])


@router.post("/records/{record_id}/predict")
def predict_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    """Returns the saved screening. It is calculated the first time and after a model change (US-35)."""
    record = get_record_or_404(record_id, db, current_user)
    result = record.analysis_result
    if result and result.get("model_checksum", model_checksum()) != model_checksum():
        result = None
    if not result:
        if not storage.ensure_local(source_path(record)):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "The EEG file is not available.")
        try:
            report = None
            if not storage.ensure_local(output_path(record)):
                report = run_preprocessing(record)
            result = {**run_screening(record), **report_stamp(db)}
        except InvalidSignalError as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))
        if can_modify_record(record, current_user):
            if report:
                record.preprocessing_report = report
            save_screening(record, result)
            db.commit()
    return {
        "record_id": record_id,
        "subject_code": record.subject_id,
        "risk_level": record.risk_level,
        "screening_result": result,
    }


@router.get("/records/{record_id}/images")
def record_images(
    record_id: int,
    method: Literal["stft", "cwt"] = "stft",
    epoch: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    """US-31 to US-35: one image grid, the image settings and the CNN result."""
    record = get_record_or_404(record_id, db, current_user)
    source, clean = source_path(record), output_path(record)
    if not storage.ensure_local(source):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The EEG file is not available.")
    try:
        if not storage.ensure_local(clean):
            run_preprocessing(record)
        key = recording_key(source)
        images, names, settings, saved = get_images(source, clean, method, key)
        if epoch >= len(images):
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"This recording has {len(images)} sections.")
        grid = build_grid(images[epoch : epoch + 1], names)[0, :, :, 0]
        result = get_cnn_result(source, clean, key)
    except InvalidSignalError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))
    buffer = io.BytesIO()
    Image.fromarray((matplotlib.colormaps["viridis"](grid)[..., :3] * 255).astype(np.uint8)).save(buffer, "PNG")
    return {
        "record_id": record_id,
        "epoch": epoch,
        "epochs": len(images),
        "channels": GRID_CHANNELS,
        "image": "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode(),
        "settings": settings,
        "from_saved": saved,
        "cnn": result,
    }

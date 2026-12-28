from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import EEGRecord, User
from backend.auth.security import get_current_user
from backend.ml.predictor import predict_eeg_file

router = APIRouter(
    prefix="/ml",
    tags=["ML Screening & Prediction (US-21+)"],
)

EEG_UPLOAD_DIR = Path("uploads/eeg_anonymized")


@router.post("/records/{record_id}/predict")
def predict_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.query(EEGRecord).filter(EEGRecord.id == record_id).first()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"EEG record {record_id} not found.",
        )

    if not record.sanitized_filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No EEG file associated with this record.",
        )

    file_path = EEG_UPLOAD_DIR / Path(record.sanitized_filename).name
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"EEG file not found on disk: {file_path}",
        )

    result = predict_eeg_file(str(file_path))
    return {
        "record_id": record_id,
        "subject_code": record.subject_id,
        "screening_result": result,
    }
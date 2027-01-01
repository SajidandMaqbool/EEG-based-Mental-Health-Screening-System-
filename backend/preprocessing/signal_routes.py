from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend import storage
from backend.access import can_modify_record, get_record_or_404, require_analyst
from backend.database import get_db
from backend.ml.screening import output_path, run_preprocessing, source_path
from backend.models import User
from backend.preprocessing.signal_pipeline import InvalidSignalError

router = APIRouter(
    prefix="/preprocessing",
    tags=["Signal Preprocessing & Noise Filtering (US-16 to US-20)"],
)


@router.post("/records/{record_id}/run-all")
def run_full_preprocessing_pipeline(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    """Returns the saved pipeline report, or runs US-16 to US-20 the first time."""
    record = get_record_or_404(record_id, db, current_user)
    report = record.preprocessing_report
    if not report or not storage.ensure_local(output_path(record)):
        if not storage.ensure_local(source_path(record)):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "The EEG file is not available.")
        try:
            report = run_preprocessing(record)
        except InvalidSignalError as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))
        if can_modify_record(record, current_user):
            record.preprocessing_report = report
            db.commit()
    return {
        "record_id": record_id,
        "subject_code": record.subject_id,
        "pipeline_status": "completed",
        "details": report,
    }

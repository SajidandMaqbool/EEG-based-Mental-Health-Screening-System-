from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.access import can_modify_record, get_record_or_404
from backend.auth.security import get_current_user
from backend.database import get_db
from backend.ml.screening import (
    output_path,
    run_preprocessing,
    run_screening,
    save_screening,
    source_path,
)
from backend.models import User
from backend.preprocessing.signal_pipeline import InvalidSignalError

router = APIRouter(prefix="/ml", tags=["ML Screening & Biomarkers (US-21 to US-25)"])


@router.post("/records/{record_id}/predict")
def predict_record(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns the saved screening, or calculates it the first time."""
    record = get_record_or_404(record_id, db, current_user)
    result = record.analysis_result
    if not result:
        if not source_path(record).exists():
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "The EEG file is not available.")
        try:
            report = None
            if not output_path(record).exists():
                report = run_preprocessing(record)
            result = run_screening(record)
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

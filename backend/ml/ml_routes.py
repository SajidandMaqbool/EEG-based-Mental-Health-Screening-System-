from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend import storage
from backend.access import can_modify_record, get_record_or_404, require_analyst
from backend.database import get_db
from backend.governance.report_settings import report_stamp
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
    current_user: User = Depends(require_analyst),
):
    """Returns the saved screening, or calculates it the first time."""
    record = get_record_or_404(record_id, db, current_user)
    result = record.analysis_result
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

"""US-30: the disclaimer and AI release label stamped on every screening result."""
import hashlib
from functools import lru_cache

from sqlalchemy.orm import Session

from backend.ml.predictor import MODEL_PATH
from backend.models import ReportTemplate

DEFAULT_TEMPLATE = {
    "name": "Default",
    "disclaimer": (
        "The preprocessing metrics and ML/MDD risk predictions are an AI screening aid only and "
        "do not constitute a confirmed medical diagnosis. All outputs must be reviewed by a "
        "PMDC-registered clinician."
    ),
    "model_version": "XGBoost v1.0",
}


@lru_cache
def model_checksum() -> str:
    """Identifies the actual model file, whatever label the admin gives it."""
    return hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()[:12]


def active_template(db: Session) -> ReportTemplate:
    template = (
        db.query(ReportTemplate)
        .filter(ReportTemplate.is_active.is_(True))
        .order_by(ReportTemplate.id.desc())
        .first()
    )
    if not template:
        template = ReportTemplate(**DEFAULT_TEMPLATE, is_active=True)
        db.add(template)
        db.commit()
    return template


def report_stamp(db: Session) -> dict:
    template = active_template(db)
    return {
        "model_version": template.model_version,
        "model_checksum": model_checksum(),
        "disclaimer": template.disclaimer,
    }

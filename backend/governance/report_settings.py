"""US-30: the disclaimer and AI release label stamped on every screening result."""
from sqlalchemy.orm import Session

from backend.ml.classifiers import checksum as model_checksum
from backend.models import ReportTemplate

DEFAULT_TEMPLATE = {
    "name": "Default",
    "disclaimer": (
        "The preprocessing metrics and ML/MDD risk predictions are an AI screening aid only and "
        "do not constitute a confirmed medical diagnosis. All outputs must be reviewed by a "
        "PMDC-registered clinician."
    ),
    "model_version": "XGBoost + SVM v2.0",
}


def active_template(db: Session) -> ReportTemplate:
    template = (
        db.query(ReportTemplate)
        .filter(ReportTemplate.is_active.is_(True))
        .order_by(ReportTemplate.id.desc())
        .first()
    )
    if template and (template.name, template.model_version) == ("Default", "XGBoost v1.0"):
        template.is_active = False  # Databases from before US-36 still carry the label of the removed model
        template = None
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

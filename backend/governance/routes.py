"""US-26 to US-30: system governance (admin only, except reading the active disclaimer)."""
import csv
import io
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.access import is_approved
from backend.auth.auth_routes import LICENSE_DIR, add_audit, require_admin
from backend.auth.security import get_current_user
from backend.database import get_db
from backend.governance.report_settings import active_template, model_checksum
from backend.models import AuditLog, Clinic, EEGRecord, ReportTemplate, User

router = APIRouter(tags=["System Governance (US-26 to US-30)"])

STORAGE_DIRS = [Path("uploads"), LICENSE_DIR]
EXPORT_LIMIT = 50_000


class CleanModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, from_attributes=True, protected_namespaces=())


# ==================== US-26 & US-27: Security signals and analytics ====================

@router.get("/admin/failed-logins")
def failed_logins_by_account(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """US-26: failed logins per account in the last 24 hours, to spot compromised accounts."""
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    rows = (
        db.query(func.lower(AuditLog.user_email), func.count())
        .filter(AuditLog.action == "LOGIN_FAILED", AuditLog.created_at >= since)
        .group_by(func.lower(AuditLog.user_email))
        .all()
    )
    return {email: count for email, count in rows if email}


def storage_bytes() -> int:
    return sum(
        path.stat().st_size for folder in STORAGE_DIRS if folder.exists()
        for path in folder.rglob("*") if path.is_file()
    )


@router.get("/admin/analytics")
def system_analytics(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """US-27: live platform counters."""
    clinicians = db.query(User).filter(User.role == "clinician")
    records = db.query(EEGRecord)
    return {
        "clinicians_registered": clinicians.count(),
        "clinicians_approved": clinicians.filter(
            func.lower(User.verification_status) == "approved"
        ).count(),
        "clinics_active": db.query(Clinic).filter(Clinic.is_active.is_(True)).count(),
        "screenings_processed": records.filter(EEGRecord.screened_at.is_not(None)).count(),
        "screenings_failed": records.filter(EEGRecord.processing_status == "failed").count(),
        "recordings_total": records.count(),
        "storage_bytes": storage_bytes(),
    }


# ==================== US-28: Audit logs ====================

class AuditLogItem(CleanModel):
    id: int
    user_email: Optional[str]
    action: str
    details: Optional[str]
    created_at: datetime


def _filter_logs(db: Session, action, email, start, end, failed_only):
    query = db.query(AuditLog)
    if failed_only:
        query = query.filter(AuditLog.action.in_(["LOGIN_FAILED", "LOGIN_BLOCKED"]))
    if action:
        query = query.filter(AuditLog.action == action)
    if email:
        query = query.filter(AuditLog.user_email.icontains(email.strip(), autoescape=True))
    if start:
        query = query.filter(AuditLog.created_at >= datetime.combine(start, time.min, timezone.utc))
    if end:
        query = query.filter(
            AuditLog.created_at < datetime.combine(end + timedelta(days=1), time.min, timezone.utc)
        )
    return query.order_by(AuditLog.id.desc())


@router.get("/admin/audit-logs")
def list_audit_logs(
    action: Optional[str] = None,
    email: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    failed_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    query = _filter_logs(db, action, email, start_date, end_date, failed_only)
    return {
        "total": query.count(),
        "page": page,
        "page_size": page_size,
        "actions": sorted(row[0] for row in db.query(AuditLog.action).distinct()),
        "logs": [
            AuditLogItem.model_validate(log)
            for log in query.offset((page - 1) * page_size).limit(page_size)
        ],
    }


def _csv_safe(value) -> str:
    """Stops spreadsheet apps running text such as '=cmd()' typed into a login form."""
    text = "" if value is None else str(value)
    return f"'{text}" if text[:1] in {"=", "+", "-", "@", "\t", "\r"} else text


@router.get("/admin/audit-logs/export")
def export_audit_logs(
    action: Optional[str] = None,
    email: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    failed_only: bool = False,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    rows = _filter_logs(db, action, email, start_date, end_date, failed_only).limit(EXPORT_LIMIT).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "time_utc", "user", "action", "details"])
    for log in rows:
        writer.writerow(
            [log.id, log.created_at.isoformat(), *map(_csv_safe, (log.user_email, log.action, log.details))]
        )
    add_audit(db, admin.email, "AUDIT_LOG_EXPORTED", f"{len(rows)} entries")
    db.commit()
    return Response(
        buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=audit_logs.csv"},
    )


# ==================== US-29: Clinics and staff assignment ====================

class ClinicInput(CleanModel):
    name: str = Field(min_length=2, max_length=150)
    city: Optional[str] = Field(default=None, max_length=100)
    is_active: bool = True


class ClinicItem(CleanModel):
    id: int
    name: str
    city: Optional[str]
    is_active: bool
    staff_count: int = 0


class AssignmentInput(BaseModel):
    clinic_id: Optional[int] = None
    supervisor_id: Optional[int] = None


def _check_clinic_name(db: Session, name: str, ignore_id: Optional[int] = None) -> None:
    clash = db.query(Clinic).filter(func.lower(Clinic.name) == name.lower()).first()
    if clash and clash.id != ignore_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A clinic with this name already exists.")


def _clinic_or_404(db: Session, clinic_id: int) -> Clinic:
    clinic = db.get(Clinic, clinic_id)
    if not clinic:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Clinic not found.")
    return clinic


@router.get("/admin/clinics", response_model=list[ClinicItem])
def list_clinics(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    counts = dict(db.query(User.clinic_id, func.count()).group_by(User.clinic_id).all())
    items = []
    for clinic in db.query(Clinic).order_by(Clinic.name):
        item = ClinicItem.model_validate(clinic)
        item.staff_count = counts.get(clinic.id, 0)
        items.append(item)
    return items


@router.post("/admin/clinics", response_model=ClinicItem, status_code=status.HTTP_201_CREATED)
def create_clinic(
    payload: ClinicInput, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    _check_clinic_name(db, payload.name)
    clinic = Clinic(**payload.model_dump())
    db.add(clinic)
    add_audit(db, admin.email, "CLINIC_CREATED", payload.name)
    db.commit()
    return clinic


@router.put("/admin/clinics/{clinic_id}", response_model=ClinicItem)
def update_clinic(
    clinic_id: int,
    payload: ClinicInput,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    clinic = _clinic_or_404(db, clinic_id)
    _check_clinic_name(db, payload.name, ignore_id=clinic_id)
    for field, value in payload.model_dump().items():
        setattr(clinic, field, value)
    add_audit(db, admin.email, "CLINIC_UPDATED", f"{clinic.name} (active={clinic.is_active})")
    db.commit()
    return clinic


@router.patch("/admin/users/{user_id}/assignment")
def assign_staff(
    user_id: int,
    payload: AssignmentInput,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Links a user to a clinic, and a lab technician to a supervising clinician there."""
    user = db.get(User, user_id)
    if not user or user.role == "admin":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Staff member not found.")

    if payload.clinic_id is not None:
        clinic = _clinic_or_404(db, payload.clinic_id)
        if not clinic.is_active:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "This clinic is not active.")

    if payload.supervisor_id is not None:
        supervisor = db.get(User, payload.supervisor_id)
        if user.role != "technician":
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only lab technicians have a supervisor.")
        if (
            not supervisor
            or supervisor.role != "clinician"
            or not is_approved(supervisor)
            or payload.clinic_id is None
            or supervisor.clinic_id != payload.clinic_id
        ):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                "The supervisor must be an approved clinician in the same clinic.",
            )

    if user.clinic_id != payload.clinic_id:
        # A clinician who moves no longer supervises technicians at the old clinic
        db.query(User).filter(User.supervisor_id == user.id).update({"supervisor_id": None})
    user.clinic_id = payload.clinic_id
    user.supervisor_id = payload.supervisor_id
    add_audit(
        db, admin.email, "STAFF_ASSIGNED",
        f"Target: {user.email} | clinic={payload.clinic_id} | supervisor={payload.supervisor_id}",
    )
    db.commit()
    return {"user_id": user.id, "clinic_id": user.clinic_id, "supervisor_id": user.supervisor_id}


# ==================== US-30: Disclaimer templates and AI release ====================

class TemplateInput(CleanModel):
    name: str = Field(min_length=2, max_length=100)
    disclaimer: str = Field(min_length=20, max_length=2000)
    model_version: str = Field(min_length=1, max_length=60)


class TemplateItem(CleanModel):
    id: int
    name: str
    disclaimer: str
    model_version: str
    is_active: bool
    created_at: datetime


def _activate(db: Session, template: ReportTemplate, admin: User) -> None:
    db.query(ReportTemplate).update({"is_active": False})
    template.is_active = True
    db.add(template)
    add_audit(
        db, admin.email, "REPORT_TEMPLATE_ACTIVATED", f"{template.name} | {template.model_version}"
    )
    db.commit()


@router.get("/report-settings/active")
def get_active_settings(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    template = active_template(db)
    return {
        "disclaimer": template.disclaimer,
        "model_version": template.model_version,
        "model_checksum": model_checksum(),
    }


@router.get("/admin/report-templates", response_model=list[TemplateItem])
def list_templates(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    active_template(db)
    return db.query(ReportTemplate).order_by(ReportTemplate.id.desc()).all()


@router.post(
    "/admin/report-templates", response_model=TemplateItem, status_code=status.HTTP_201_CREATED
)
def save_template(
    payload: TemplateInput, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    """Every save is a new version, so older wording stays traceable. The new one goes live."""
    template = ReportTemplate(**payload.model_dump(), created_by=admin.id)
    _activate(db, template, admin)
    return template


@router.post("/admin/report-templates/{template_id}/activate", response_model=TemplateItem)
def activate_template(
    template_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)
):
    template = db.get(ReportTemplate, template_id)
    if not template:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Template not found.")
    _activate(db, template, admin)
    return template

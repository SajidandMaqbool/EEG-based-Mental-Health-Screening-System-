"""Shared record/subject permission rules, used by every EEG, preprocessing and ML route."""
from fastapi import Depends, HTTPException, status
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from backend.auth.security import get_current_user
from backend.database import get_db
from backend.models import Clinic, EEGRecord, SubjectProfile, User


def is_admin(user: User) -> bool:
    return (user.role or "").lower() == "admin"


def is_approved(user: User) -> bool:
    return (user.verification_status or "").lower() == "approved" and not user.is_suspended


def require_uploader(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> User:
    """
    US-03 & US-29: approved clinicians, and approved lab technicians who have been
    assigned to a clinic and a supervising clinician.
    """
    role = (current_user.role or "").lower()
    if role not in {"clinician", "technician"}:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only clinicians and lab technicians can perform this action."
        )
    if not is_approved(current_user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "An admin must approve your account before you can do this."
        )
    if role == "technician" and not (current_user.clinic_id and current_user.supervisor_id):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "An admin must assign you to a clinic and supervisor first."
        )
    if current_user.clinic_id and not db.get(Clinic, current_user.clinic_id).is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your clinic is not active.")
    return current_user


def require_analyst(current_user: User = Depends(get_current_user)) -> User:
    """Lab technicians upload recordings but do not open clinical AI results."""
    if (current_user.role or "").lower() == "technician":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Lab technicians cannot open AI results.")
    return current_user


def _in_clinic_scope(query, model, owner_column, user: User):
    """US-29: a user's own clinic, plus their own items that belong to no clinic."""
    own_unassigned = and_(model.clinic_id.is_(None), owner_column == user.id)
    if user.clinic_id and is_approved(user):
        return query.filter(or_(model.clinic_id == user.clinic_id, own_unassigned))
    return query.filter(own_unassigned)


def scope_records(query, user: User):
    """Admins see everything; staff see active records of their clinic only."""
    if is_admin(user):
        return query
    query = _in_clinic_scope(
        query.filter(EEGRecord.is_archived.is_(False)), EEGRecord, EEGRecord.uploaded_by, user
    )
    if (user.role or "").lower() == "technician":
        query = query.filter(EEGRecord.uploaded_by == user.id)
    return query


def scope_subjects(query, user: User):
    if is_admin(user):
        return query
    return _in_clinic_scope(
        query.filter(SubjectProfile.is_archived.is_(False)),
        SubjectProfile, SubjectProfile.created_by, user,
    )


def get_record_or_404(record_id: int, db: Session, user: User) -> EEGRecord:
    """404 (not 403) for other people's records, so IDs cannot be probed."""
    record = scope_records(db.query(EEGRecord).filter(EEGRecord.id == record_id), user).first()
    if not record:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"EEG record {record_id} not found.")
    return record


def get_subject_or_404(subject_code: str, db: Session, user: User) -> SubjectProfile:
    code = subject_code.strip().upper()
    subject = scope_subjects(
        db.query(SubjectProfile).filter(SubjectProfile.subject_code == code), user
    ).first()
    if not subject:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Subject '{code}' not found.")
    return subject


def can_modify_record(record: EEGRecord, user: User) -> bool:
    """Researchers are read-only: their runs never change a clinic's record."""
    return is_admin(user) or (user.role or "").lower() == "clinician"


def can_manage_subject(subject: SubjectProfile, user: User, db: Session) -> bool:
    """Archive/delete: admins, the clinician who created it, or the technician's supervisor."""
    if is_admin(user):
        return True
    if (user.role or "").lower() != "clinician":
        return False
    creator = db.get(User, subject.created_by)
    return subject.created_by == user.id or (creator is not None and creator.supervisor_id == user.id)

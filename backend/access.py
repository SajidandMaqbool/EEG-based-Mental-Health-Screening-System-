"""Shared record/subject permission rules, used by every EEG, preprocessing and ML route."""
from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.auth.security import get_current_user
from backend.models import EEGRecord, SubjectProfile, User


def is_admin(user: User) -> bool:
    return (user.role or "").lower() == "admin"


def is_approved(user: User) -> bool:
    return (user.verification_status or "").lower() == "approved" and not user.is_suspended


def is_approved_researcher(user: User) -> bool:
    return (user.role or "").lower() == "researcher" and is_approved(user)


def require_verified_clinician(current_user: User = Depends(get_current_user)) -> User:
    """US-03: only clinicians approved by an admin may work with patients."""
    if (current_user.role or "").lower() != "clinician":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only clinicians can perform this action.")
    if not is_approved(current_user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Your medical license must be approved by an admin before you can do this.",
        )
    return current_user


def scope_records(query, user: User):
    """Admins see everything, approved researchers see active records, others see their own."""
    if is_admin(user):
        return query
    query = query.filter(EEGRecord.is_archived.is_(False))
    if is_approved_researcher(user):
        return query
    return query.filter(EEGRecord.uploaded_by == user.id)


def scope_subjects(query, user: User):
    if is_admin(user):
        return query
    query = query.filter(SubjectProfile.is_archived.is_(False))
    if is_approved_researcher(user):
        return query
    return query.filter(SubjectProfile.created_by == user.id)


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
    """Researchers are read-only: their runs never change a clinician's record."""
    return is_admin(user) or record.uploaded_by == user.id

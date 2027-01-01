from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Date, ForeignKey, Text, Boolean, Float, JSON
from sqlalchemy.orm import relationship
from backend.database import Base


class Clinic(Base):
    """US-29: an institution. Staff only see screenings that belong to their clinic."""
    __tablename__ = "clinics"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), unique=True, nullable=False)
    city = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ReportTemplate(Base):
    """US-30: a version of the disclaimer and AI release label. Exactly one is active."""
    __tablename__ = "report_templates"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    disclaimer = Column(Text, nullable=False)
    model_version = Column(String(60), nullable=False)
    is_active = Column(Boolean, default=False, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(30), nullable=False, default="clinician")  # clinician, technician, researcher, admin

    # US-29: clinic membership; technicians also have a supervising clinician
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True, index=True)
    supervisor_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    # US-02 & US-04: Enhanced License Verification & Audit
    license_file_path = Column(String(255), nullable=True)
    degree_file_path = Column(String(255), nullable=True)
    verification_status = Column(String(30), default="pending")  # pending, approved, rejected, suspended
    pmdc_number = Column(String(50), nullable=True, index=True)  # e.g., 12345-P
    license_expiry_date = Column(Date, nullable=True)            # e.g., 2028-12-31
    rejection_reason = Column(Text, nullable=True)               # Reason if admin rejects
    verified_by = Column(Integer, ForeignKey("users.id"), nullable=True)  # Admin user ID
    verified_at = Column(DateTime(timezone=True), nullable=True)          # Verification timestamp
    is_suspended = Column(Boolean, default=False, nullable=False)         # Admin suspend/revoke flag

    # 2FA (Email OTP) Security
    is_2fa_enabled = Column(Boolean, default=True, nullable=False)
    otp_code = Column(String(6), nullable=True)
    otp_expires_at = Column(DateTime(timezone=True), nullable=True)
    otp_attempts = Column(Integer, nullable=True, default=0)

    # US-05: Session tracking
    last_active_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    eeg_records = relationship("EEGRecord", back_populates="owner")
    subject_profiles = relationship("SubjectProfile", back_populates="created_by_user")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")


class SubjectProfile(Base):
    """US-07 & US-10: Anonymous patient profile linked to SUBJ-XXXX and retention/archiving."""
    __tablename__ = "subject_profiles"

    id = Column(Integer, primary_key=True, index=True)
    subject_code = Column(String(40), unique=True, index=True, nullable=False)  # e.g., SUBJ-1026
    age_group = Column(String(30), nullable=False)        # e.g., 18-25, 26-35, 36-45
    biological_sex = Column(String(20), nullable=False)   # e.g., Male, Female, Other
    baseline_phq9 = Column(Integer, nullable=True)        # Optional baseline PHQ-9 score (0-27)

    # US-10: Archiving & retention tracking
    is_archived = Column(Boolean, default=False, index=True, nullable=False)
    archived_at = Column(DateTime(timezone=True), nullable=True)

    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    created_by_user = relationship("User", back_populates="subject_profiles")
    eeg_records = relationship(
        "EEGRecord",
        back_populates="subject_profile",
        cascade="all, delete-orphan",
    )


class EEGRecord(Base):
    __tablename__ = "eeg_records"

    id = Column(Integer, primary_key=True, index=True)
    subject_id = Column(String(40), index=True, nullable=False)  # e.g., SUBJ-1026 (multiple sessions allowed for US-09)
    subject_profile_id = Column(Integer, ForeignKey("subject_profiles.id"), nullable=True, index=True)

    # US-09: Follow-up session tracking
    session_number = Column(Integer, default=1, nullable=False)

    # US-08: Screening risk level for filtering
    risk_level = Column(String(20), default="Pending", index=True, nullable=False)  # Low, Moderate, High, Pending
    risk_score = Column(Float, nullable=True)

    original_filename = Column(String(255), nullable=False)
    sanitized_filename = Column(String(255), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    anonymization_status = Column(String(30), default="anonymized")
    notes = Column(Text, nullable=True)

    # US-15: Background async processing status
    processing_status = Column(String(30), default="queued", index=True, nullable=False)  # queued, processing, completed, failed
    processing_error = Column(Text, nullable=True)

    # US-16 to US-25: Saved results, so a case reopens without recalculating
    preprocessing_report = Column(JSON, nullable=True)
    analysis_result = Column(JSON, nullable=True)
    faa_index = Column(Float, nullable=True)  # US-24: mean Frontal Alpha Asymmetry
    screened_at = Column(DateTime(timezone=True), nullable=True)

    # US-10: Record archiving flag
    is_archived = Column(Boolean, default=False, index=True, nullable=False)
    archived_at = Column(DateTime(timezone=True), nullable=True)

    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    owner = relationship("User", back_populates="eeg_records")
    subject_profile = relationship("SubjectProfile", back_populates="eeg_records")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_email = Column(String(150), nullable=True)
    action = Column(String(100), nullable=False)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class Notification(Base):
    """Saved notifications for Admin and Clinicians/Researchers."""
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(120), nullable=False)
    message = Column(Text, nullable=False)
    notif_type = Column(String(30), default="info", nullable=False)  # info, success, warning, error
    is_read = Column(Boolean, default=False, index=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="notifications")

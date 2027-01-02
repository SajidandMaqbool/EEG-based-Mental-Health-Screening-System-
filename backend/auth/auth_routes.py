import io
import os
import secrets
import smtplib
from datetime import date, datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape
from pathlib import Path
from typing import List, Literal, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm
from PIL import Image, ImageDraw, ImageFont
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy.orm import Session
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

from backend import storage
from backend.config import ADMIN_EMAILS, IS_PRODUCTION
from backend.database import get_db
from backend.models import AuditLog, Notification, User
from backend.auth.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)

router = APIRouter(prefix="/auth", tags=["Authentication & RBAC"])

LICENSE_DIR = Path("private_licenses")  # Never served as static files
LICENSE_DIR.mkdir(exist_ok=True)
MAX_LICENSE_BYTES = 5 * 1024 * 1024
MAX_OTP_ATTEMPTS = 5


# ---------- Pydantic Schemas ----------

class RegisterRequest(BaseModel):
    full_name: str
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    role: str = "clinician"


class GoogleLoginRequest(BaseModel):
    credential: str
    role: str = "clinician"


class Verify2FARequest(BaseModel):
    email: EmailStr
    otp_code: str


class Toggle2FARequest(BaseModel):
    enabled: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    verification_status: Optional[str] = "Pending"
    license_file_path: Optional[str] = None
    degree_file_path: Optional[str] = None
    pmdc_number: Optional[str] = None
    license_expiry_date: Optional[date] = None
    rejection_reason: Optional[str] = None
    verified_by: Optional[int] = None
    verified_at: Optional[datetime] = None
    is_suspended: bool = False
    clinic_id: Optional[int] = None
    supervisor_id: Optional[int] = None
    last_active_at: Optional[datetime] = None
    is_2fa_enabled: Optional[bool] = True

    model_config = ConfigDict(from_attributes=True)


class VerifyUserRequest(BaseModel):
    status: Literal["Approved", "Rejected", "Suspended", "Pending"]
    rejection_reason: Optional[str] = Field(default=None, max_length=500)


class NotificationResponse(BaseModel):
    id: int
    user_id: int
    title: str
    message: str
    notif_type: str
    is_read: bool
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# ---------- Helpers ----------

def add_audit(db: Session, email: Optional[str], action: str, details: str = "") -> None:
    db.add(AuditLog(user_email=email, action=action, details=details))


def check_admin_allowed(email: str, db: Session) -> None:
    """Admin accounts are limited to ADMIN_EMAILS, and to one account."""
    if email.lower() not in ADMIN_EMAILS:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "This email is not allowed to create an Admin account. Add it to ADMIN_EMAILS in .env.",
        )
    if db.query(User).filter(User.role == "admin").first():
        raise HTTPException(status.HTTP_403_FORBIDDEN, "An Admin account already exists.")


def check_not_suspended(user: User, db: Session) -> None:
    if user.is_suspended:
        add_audit(db, user.email, "LOGIN_BLOCKED", "Suspended account tried to sign in")
        db.commit()
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"Account suspended: {user.rejection_reason or 'contact the admin.'}",
        )


def session_response(user: User, db: Session) -> dict:
    """Starts a fresh session. Resetting last_active_at prevents a permanent US-05 lockout."""
    user.last_active_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "access_token": create_access_token(data={"sub": user.email, "role": user.role}),
        "token_type": "bearer",
        "user": UserResponse.model_validate(user).model_dump(mode="json"),
    }


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    if (current_user.role or "").lower() != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied. Admin privileges required.")
    return current_user


def save_credential(upload: UploadFile, user_id: int, kind: str, pmdc_number: str) -> str:
    """Checks the real file content, watermarks images and stores under a generated name."""
    contents = upload.file.read(MAX_LICENSE_BYTES + 1)
    if len(contents) > MAX_LICENSE_BYTES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"The {kind} file exceeds 5 MB.")

    ext = Path(upload.filename or "").suffix.lower()
    if ext == ".pdf" and contents.startswith(b"%PDF-"):
        pass
    elif ext in {".png", ".jpg", ".jpeg"}:
        try:
            image = Image.open(io.BytesIO(contents)).convert("RGBA")
        except Exception:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"The {kind} image is corrupted.")
        layer = Image.new("RGBA", image.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(layer)
        text = f"FOR MINDPULSE VERIFICATION ONLY | PMDC: {pmdc_number} | {date.today().isoformat()}"
        for y in range(40, image.height, 120):
            for x in range(20, image.width, 420):
                draw.text((x, y), text, fill=(15, 23, 42, 90), font=ImageFont.load_default())
        buffer = io.BytesIO()
        Image.alpha_composite(image, layer).convert("RGB").save(
            buffer, "PNG" if ext == ".png" else "JPEG"
        )
        contents = buffer.getvalue()
    else:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Invalid {kind} file. Allowed: genuine .pdf, .png, .jpg or .jpeg files.",
        )

    path = LICENSE_DIR / f"{kind}_user_{user_id}_{secrets.token_hex(8)}{ext}"
    path.write_bytes(contents)
    storage.save(path)
    return str(path)


def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    notif_type: str = "info",
):
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        notif_type=notif_type,
        is_read=False,
    )
    db.add(notif)


def send_otp_email(to_email: str, code: str, full_name: str = "User") -> bool:
    smtp_email = os.getenv("SMTP_EMAIL")
    smtp_password = os.getenv("SMTP_PASSWORD")

    if not smtp_email or not smtp_password:
        print("⚠️ SMTP_EMAIL or SMTP_PASSWORD not set in .env — skipping real email.")
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"MindPulse Security Code: {code}"
    msg["From"] = f"MindPulse Clinical Portal <{smtp_email}>"
    msg["To"] = to_email

    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 480px; margin: auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 12px; background: #ffffff;">
      <div style="background: #0f172a; padding: 14px 20px; border-radius: 8px; margin-bottom: 20px;">
        <h2 style="color: #38bdf8; margin: 0; font-size: 20px;">MindPulse</h2>
        <p style="color: #94a3b8; margin: 2px 0 0; font-size: 12px;">Clinical EEG Screening System</p>
      </div>
      <p style="color: #334155; font-size: 14px;">Assalam-o-Alaikum <strong>{escape(full_name)}</strong>,</p>
      <p style="color: #475569; font-size: 14px;">Your 6-digit Two-Factor Authentication (2FA) verification code is:</p>
      <div style="text-align: center; margin: 24px 0;">
        <span style="display: inline-block; font-size: 28px; font-weight: bold; letter-spacing: 8px; color: #0f172a; background: #f1f5f9; padding: 12px 24px; border-radius: 8px; border: 1px solid #cbd5e1;">
          {code}
        </span>
      </div>
      <p style="color: #64748b; font-size: 12.5px;">This code will expire in <strong>5 minutes</strong>. If you did not try to sign in, please ignore this email.</p>
    </div>
    """

    msg.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(smtp_email, smtp_password.replace(" ", ""))
            server.sendmail(smtp_email, to_email, msg.as_string())
        print(f"✅ Real 2FA OTP email sent to {to_email}")
        return True
    except Exception as e:
        print(f"❌ Failed to send OTP email to {to_email}: {e}")
        return False


def generate_and_send_otp(user: User, db: Session) -> str:
    code = f"{secrets.randbelow(900000) + 100000}"
    user.otp_code = code
    user.otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    user.otp_attempts = 0
    db.commit()

    sent = send_otp_email(user.email, code, user.full_name)
    if not IS_PRODUCTION:
        # Development only: lets the team log in without SMTP
        print(f"\n[DEV] 2FA code for {user.email}: {code} (valid 5 minutes)\n")
    elif not sent:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Could not send the verification email. Please try again later.",
        )
    return code


# ---------- Endpoints ----------

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == payload.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered.",
        )

    role = payload.role.lower()
    if role not in ["clinician", "technician", "researcher", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role. Choose clinician, technician, researcher, or admin.",
        )

    if role == "admin":
        check_admin_allowed(payload.email, db)

    new_user = User(
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=role,
        verification_status="Approved" if role == "admin" else "Pending",
        is_2fa_enabled=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@router.post("/login")
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        add_audit(db, form_data.username[:150], "LOGIN_FAILED", "Wrong email or password")
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    check_not_suspended(user, db)

    # 2FA Check
    if getattr(user, "is_2fa_enabled", False):
        generate_and_send_otp(user, db)
        return {
            "requires_2fa": True,
            "email": user.email,
            "message": "A 6-digit verification code has been sent to your email.",
        }

    add_audit(db, user.email, "LOGIN_SUCCESS")
    return session_response(user, db)


@router.post("/verify-2fa", response_model=TokenResponse)
def verify_2fa(payload: Verify2FARequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    invalid = HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid verification code.")
    if not user or not user.otp_code:
        raise invalid
    check_not_suspended(user, db)

    if not secrets.compare_digest(user.otp_code.encode(), payload.otp_code.strip().encode()):
        user.otp_attempts = (user.otp_attempts or 0) + 1
        add_audit(db, user.email, "LOGIN_FAILED", "Wrong 2FA code")
        if user.otp_attempts >= MAX_OTP_ATTEMPTS:
            user.otp_code = None
            user.otp_expires_at = None
        db.commit()
        raise invalid

    now = datetime.now(timezone.utc)
    if user.otp_expires_at:
        exp = user.otp_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if now > exp:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification code has expired. Please sign in again.",
            )

    # Clear OTP after successful verification
    user.otp_code = None
    user.otp_expires_at = None

    add_audit(db, user.email, "LOGIN_SUCCESS")
    return session_response(user, db)


@router.post("/2fa/toggle")
def toggle_2fa(
    payload: Toggle2FARequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user.is_2fa_enabled = payload.enabled
    if not payload.enabled:
        current_user.otp_code = None
        current_user.otp_expires_at = None
    db.commit()
    return {
        "message": f"2FA has been {'enabled' if payload.enabled else 'disabled'}.",
        "is_2fa_enabled": current_user.is_2fa_enabled,
    }


@router.post("/google")
def google_login(payload: GoogleLoginRequest, db: Session = Depends(get_db)):
    google_client_id = os.getenv("GOOGLE_CLIENT_ID")
    if not google_client_id:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="GOOGLE_CLIENT_ID is not configured on the server.",
        )

    role = payload.role.lower()
    if role not in ["clinician", "technician", "researcher", "admin"]:
        role = "clinician"

    try:
        idinfo = id_token.verify_oauth2_token(
            payload.credential,
            google_requests.Request(),
            google_client_id,
        )
    except ValueError:
        add_audit(db, None, "LOGIN_FAILED", "Invalid Google token")
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google token.",
        )

    email = idinfo.get("email")
    full_name = idinfo.get("name") or (email.split("@")[0] if email else "User")

    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google account email not found.",
        )

    user = db.query(User).filter(User.email == email).first()

    if not user:
        if role == "admin":
            check_admin_allowed(email, db)

        random_password = secrets.token_urlsafe(32)
        user = User(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(random_password),
            role=role,
            verification_status="Approved" if role == "admin" else "Pending",
            is_2fa_enabled=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    check_not_suspended(user, db)

    # 2FA Check for Google Login
    if getattr(user, "is_2fa_enabled", False):
        generate_and_send_otp(user, db)
        return {
            "requires_2fa": True,
            "email": user.email,
            "message": "A 6-digit verification code has been sent to your email.",
        }

    add_audit(db, user.email, "LOGIN_SUCCESS")
    return session_response(user, db)


@router.get("/me", response_model=UserResponse)
def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/upload-license")
def upload_license(
    file: UploadFile = File(...),
    degree: Optional[UploadFile] = File(None),
    pmdc_number: str = Form(..., min_length=4, max_length=50),
    license_expiry_date: Optional[date] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """US-02: medical license (required) and degree (optional) for admin verification."""
    pmdc = pmdc_number.strip().upper()
    if len(pmdc) < 4:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Valid PMDC Registration Number is required.")
    if license_expiry_date and license_expiry_date < date.today():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This medical license has already expired.")

    license_path = save_credential(file, current_user.id, "license", pmdc)
    degree_path = save_credential(degree, current_user.id, "degree", pmdc) if degree else None

    current_user.license_file_path = license_path
    if degree_path:
        current_user.degree_file_path = degree_path
    current_user.pmdc_number = pmdc
    current_user.license_expiry_date = license_expiry_date
    current_user.verification_status = "Pending"
    current_user.rejection_reason = None

    for admin in db.query(User).filter(User.role == "admin").all():
        create_notification(
            db=db,
            user_id=admin.id,
            title="New License Uploaded",
            message=f"{current_user.full_name} ({current_user.role}) uploaded a medical license for verification.",
        )
    add_audit(db, current_user.email, "LICENSE_UPLOADED", f"PMDC: {pmdc}")
    db.commit()
    return {
        "message": "Medical license uploaded and sent for Admin verification.",
        "pmdc_number": pmdc,
        "verification_status": current_user.verification_status,
    }


@router.get("/admin/users", response_model=List[UserResponse])
def list_all_users(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return db.query(User).all()


@router.get("/admin/users/{user_id}/license")
def view_user_license(
    user_id: int,
    doc: Literal["license", "degree"] = "license",
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """US-03: lets the admin open the submitted credentials. Every view is logged."""
    target = db.query(User).filter(User.id == user_id).first()
    path = getattr(target, f"{doc}_file_path", None) if target else None
    if not path or not storage.ensure_local(path):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No {doc} document found for this user.")
    add_audit(db, admin.email, "LICENSE_VIEWED", f"Viewed {doc} of {target.email}")
    db.commit()
    return FileResponse(path)


VERIFY_MESSAGES = {
    "Approved": ("Account Approved", "Your account has been approved by the Admin.", "success"),
    "Rejected": ("Verification Rejected", "Your verification was rejected.", "error"),
    "Suspended": ("Account Suspended", "Your account was suspended by the Admin.", "error"),
    "Pending": ("Verification Pending", "Your verification was set back to Pending.", "warning"),
}


@router.patch("/admin/users/{user_id}/verify")
def verify_user(
    user_id: int,
    payload: VerifyUserRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """US-03: approve, reject or suspend an account."""
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    if (target.role or "").lower() == "admin":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Admin accounts cannot be changed here.")

    target.verification_status = payload.status
    target.is_suspended = payload.status == "Suspended"
    target.verified_by = admin.id
    target.verified_at = datetime.now(timezone.utc)
    target.rejection_reason = None
    if payload.status in {"Rejected", "Suspended"}:
        target.rejection_reason = (payload.rejection_reason or "").strip() or "No reason given."

    title, message, notif_type = VERIFY_MESSAGES[payload.status]
    if target.rejection_reason:
        message += f" Reason: {target.rejection_reason}"
    create_notification(db, target.id, title, message, notif_type)
    add_audit(
        db,
        admin.email,
        f"USER_{payload.status.upper()}",
        f"Target: {target.email} | Reason: {target.rejection_reason or 'N/A'}",
    )
    db.commit()
    return {
        "message": f"User status updated to {payload.status}.",
        "user_id": target.id,
        "verification_status": target.verification_status,
        "rejection_reason": target.rejection_reason,
        "verified_by": target.verified_by,
        "verified_at": target.verified_at,
        "is_suspended": target.is_suspended,
    }


# ---------- Notifications Endpoints ----------

@router.get("/notifications")
def get_my_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(20)
        .all()
    )
    unread_count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read == False)
        .count()
    )
    return {
        "unread_count": unread_count,
        "notifications": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "notif_type": n.notif_type,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in items
        ],
    }


@router.patch("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notif_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )

    notif.is_read = True
    db.commit()
    return {"message": "Notification marked as read.", "id": notif.id}


@router.patch("/notifications/read-all")
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read == False)
        .update({"is_read": True})
    )
    db.commit()
    return {"message": "All notifications marked as read."}
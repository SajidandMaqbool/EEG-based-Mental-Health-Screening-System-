import os
import random
import secrets
import shutil
import smtplib
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

from backend.database import get_db
from backend.models import User, Notification
from backend.auth.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)

router = APIRouter(prefix="/auth", tags=["Authentication & RBAC"])

UPLOAD_DIR = "uploads/licenses"
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ---------- Pydantic Schemas ----------

class RegisterRequest(BaseModel):
    full_name: str
    email: EmailStr
    password: str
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
    license_file: Optional[str] = None
    is_2fa_enabled: Optional[bool] = True

    class Config:
        from_attributes = True


class VerifyUserRequest(BaseModel):
    status: str  # "Approved", "Rejected", or "Pending"


class NotificationResponse(BaseModel):
    id: int
    user_id: int
    title: str
    message: str
    notif_type: str
    is_read: bool
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ---------- Helpers ----------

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
      <p style="color: #334155; font-size: 14px;">Assalam-o-Alaikum <strong>{full_name}</strong>,</p>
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
    code = f"{random.randint(100000, 999999)}"
    user.otp_code = code
    user.otp_expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    db.commit()

    # Send real email via Gmail SMTP
    send_otp_email(user.email, code, getattr(user, "full_name", "User"))

    # Backup print in backend terminal
    print("\n========== MINDPULSE 2FA OTP ==========")
    print(f"Email: {user.email} | OTP Code: {code} (valid 5 mins)")
    print("=======================================\n")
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
    if role not in ["clinician", "researcher", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role. Choose clinician, researcher, or admin.",
        )

    # Single Admin Rule
    if role == "admin":
        existing_admin = db.query(User).filter(User.role == "admin").first()
        if existing_admin and existing_admin.email.lower() != payload.email.lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="An Admin account already exists. You do not have access to this role.",
            )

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
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # 2FA Check
    if getattr(user, "is_2fa_enabled", False):
        generate_and_send_otp(user, db)
        return {
            "requires_2fa": True,
            "email": user.email,
            "message": "A 6-digit verification code has been sent to your email.",
        }

    token = create_access_token(data={"sub": user.email, "role": user.role})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "verification_status": getattr(user, "verification_status", "Pending"),
            "is_2fa_enabled": getattr(user, "is_2fa_enabled", False),
        },
    }


@router.post("/verify-2fa", response_model=TokenResponse)
def verify_2fa(payload: Verify2FARequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    if not user.otp_code or user.otp_code != payload.otp_code.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification code.",
        )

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
    user.last_active_at = now
    db.commit()

    token = create_access_token(data={"sub": user.email, "role": user.role})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "verification_status": getattr(user, "verification_status", "Pending"),
            "is_2fa_enabled": getattr(user, "is_2fa_enabled", True),
        },
    }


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
    if role not in ["clinician", "researcher", "admin"]:
        role = "clinician"

    try:
        idinfo = id_token.verify_oauth2_token(
            payload.credential,
            google_requests.Request(),
            google_client_id,
        )
    except ValueError:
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
        # Single Admin Rule for new Google accounts
        if role == "admin":
            existing_admin = db.query(User).filter(User.role == "admin").first()
            if existing_admin and existing_admin.email.lower() != email.lower():
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="An Admin account already exists. You do not have access to this role.",
                )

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

    # 2FA Check for Google Login
    if getattr(user, "is_2fa_enabled", False):
        generate_and_send_otp(user, db)
        return {
            "requires_2fa": True,
            "email": user.email,
            "message": "A 6-digit verification code has been sent to your email.",
        }

    token = create_access_token(data={"sub": user.email, "role": user.role})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "verification_status": getattr(user, "verification_status", "Pending"),
            "is_2fa_enabled": getattr(user, "is_2fa_enabled", False),
        },
    }


@router.get("/me", response_model=UserResponse)
def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/upload-license")
def upload_license(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    allowed_extensions = {".pdf", ".png", ".jpg", ".jpeg"}
    _, ext = os.path.splitext(file.filename)
    if ext.lower() not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Allowed: .pdf, .png, .jpg, .jpeg",
        )

    filename = f"user_{current_user.id}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, filename)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    if hasattr(current_user, "license_file_path"):
        current_user.license_file_path = file_path
    elif hasattr(current_user, "license_file"):
        current_user.license_file = file_path

    if hasattr(current_user, "verification_status"):
        current_user.verification_status = "Pending"

    # Notify Admin about the new license submission
    admin_user = db.query(User).filter(User.role == "admin").first()
    if admin_user:
        create_notification(
            db=db,
            user_id=admin_user.id,
            title="New License Uploaded",
            message=f"{current_user.full_name} ({current_user.role}) uploaded a medical license for verification.",
            notif_type="info",
        )

    db.commit()
    db.refresh(current_user)

    return {
        "message": "Medical license uploaded successfully and sent for Admin verification.",
        "filename": filename,
        "verification_status": getattr(current_user, "verification_status", "Pending"),
    }


@router.get("/admin/users", response_model=List[UserResponse])
def list_all_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role.lower() != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Admin privileges required.",
        )

    return db.query(User).all()


@router.patch("/admin/users/{user_id}/verify")
def verify_user(
    user_id: int,
    payload: VerifyUserRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role.lower() != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Only admins can verify users.",
        )

    if payload.status not in ["Approved", "Rejected", "Pending"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid status. Must be Approved, Rejected, or Pending.",
        )

    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    if hasattr(target_user, "verification_status"):
        target_user.verification_status = payload.status

    # Notify the Clinician/Researcher about Admin's decision
    if payload.status == "Approved":
        create_notification(
            db=db,
            user_id=target_user.id,
            title="License Approved",
            message="Your medical license has been approved by the Admin. You now have full access to EEG screening.",
            notif_type="success",
        )
    elif payload.status == "Rejected":
        create_notification(
            db=db,
            user_id=target_user.id,
            title="License Rejected",
            message="Your medical license verification was rejected. Please re-upload a valid document.",
            notif_type="error",
        )
    else:
        create_notification(
            db=db,
            user_id=target_user.id,
            title="Verification Status Pending",
            message="Your license verification status has been set to Pending by the Admin.",
            notif_type="warning",
        )

    db.commit()
    db.refresh(target_user)

    return {
        "message": f"User status updated to {payload.status}.",
        "user_id": target_user.id,
        "verification_status": getattr(target_user, "verification_status", payload.status),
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
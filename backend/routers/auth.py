import os
import shutil
from datetime import date, datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from PIL import Image, ImageDraw, ImageFont

# ... aapke purane imports (get_db, get_current_user, User, AuditLog, UserVerificationUpdate, router, etc.) ...

UPLOAD_DIR = "private_licenses"  # Public static folder se bahar (HIPAA-aligned)
os.makedirs(UPLOAD_DIR, exist_ok=True)


def apply_watermark(image_path: str, pmdc_text: str):
    """Applies a light security watermark to uploaded license images."""
    try:
        img = Image.open(image_path).convert("RGBA")
        txt_layer = Image.new("RGBA", img.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(txt_layer)

        watermark_text = (
            f"FOR MINDPULSE VERIFICATION ONLY  |  PMDC: {pmdc_text}  |  "
            f"{datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
        )
        font = ImageFont.load_default()

        width, height = img.size
        # Diagonal repeating light watermark
        for y in range(40, height, 120):
            for x in range(20, width, 320):
                draw.text((x, y), watermark_text, fill=(15, 23, 42, 70), font=font)

        watermarked = Image.alpha_composite(img, txt_layer).convert("RGB")
        watermarked.save(image_path)
    except Exception:
        # Agar PDF ho ya Pillow parse na kar sake to silently skip
        pass


@router.post("/upload-license")
async def upload_license(
    file: UploadFile = File(...),
    pmdc_number: str = Form(...),
    license_expiry_date: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    allowed_exts = {".pdf", ".png", ".jpg", ".jpeg"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=400,
            detail="Only .pdf, .png, .jpg, or .jpeg files are allowed.",
        )

    if not pmdc_number or len(pmdc_number.strip()) < 4:
        raise HTTPException(
            status_code=400,
            detail="Valid PMDC Registration Number is required.",
        )

    expiry_date_obj = None
    if license_expiry_date:
        try:
            expiry_date_obj = date.fromisoformat(license_expiry_date)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid expiry date format. Use YYYY-MM-DD.",
            )

    filename = f"license_user_{current_user.id}_{int(datetime.now(timezone.utc).timestamp())}{ext}"
    file_path = os.path.join(UPLOAD_DIR, filename)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Apply watermark if image
    if ext in {".png", ".jpg", ".jpeg"}:
        apply_watermark(file_path, pmdc_number.strip().upper())

    current_user.license_file_path = file_path
    current_user.pmdc_number = pmdc_number.strip().upper()
    current_user.license_expiry_date = expiry_date_obj
    current_user.verification_status = "pending"
    current_user.rejection_reason = None  # Re-submit par purana reason clear

    db.add(
        AuditLog(
            user_email=current_user.email,
            action="LICENSE_UPLOADED",
            details=f"PMDC: {current_user.pmdc_number}, Expiry: {expiry_date_obj}",
        )
    )
    db.commit()
    db.refresh(current_user)

    return {
        "message": "Medical license uploaded with security watermark and sent for Admin verification.",
        "pmdc_number": current_user.pmdc_number,
        "verification_status": current_user.verification_status,
    }


@router.get("/admin/users/{user_id}/license")
def view_user_license(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role.lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required.")

    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user or not target_user.license_file_path:
        raise HTTPException(status_code=404, detail="License document not found.")

    if not os.path.exists(target_user.license_file_path):
        raise HTTPException(status_code=404, detail="License file missing on server.")

    # Audit log for viewing sensitive document
    db.add(
        AuditLog(
            user_email=current_user.email,
            action="LICENSE_VIEWED",
            details=f"Admin viewed license for {target_user.email} (PMDC: {target_user.pmdc_number})",
        )
    )
    db.commit()

    return FileResponse(target_user.license_file_path)


@router.patch("/admin/users/{user_id}/verify")
def verify_user(
    user_id: int,
    payload: UserVerificationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role.lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin access required.")

    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found.")

    status_clean = payload.status.strip().capitalize()
    if status_clean not in {"Approved", "Rejected", "Suspended"}:
        raise HTTPException(
            status_code=400,
            detail="Status must be Approved, Rejected, or Suspended.",
        )

    target_user.verification_status = status_clean
    target_user.verified_by = current_user.id
    target_user.verified_at = datetime.now(timezone.utc)

    if status_clean == "Rejected":
        target_user.rejection_reason = (
            payload.rejection_reason or "Document could not be verified."
        ).strip()
        target_user.is_suspended = False
    elif status_clean == "Suspended":
        target_user.rejection_reason = (
            payload.rejection_reason or "Account suspended by Admin."
        ).strip()
        target_user.is_suspended = True
    else:  # Approved
        target_user.rejection_reason = None
        target_user.is_suspended = False

    db.add(
        AuditLog(
            user_email=current_user.email,
            action=f"USER_{status_clean.upper()}",
            details=(
                f"Target: {target_user.email} | PMDC: {target_user.pmdc_number} | "
                f"Reason: {target_user.rejection_reason or 'N/A'}"
            ),
        )
    )
    db.commit()
    db.refresh(target_user)

    return {
        "message": f"User status updated to {status_clean}.",
        "verification_status": target_user.verification_status,
        "rejection_reason": target_user.rejection_reason,
        "verified_by": target_user.verified_by,
        "verified_at": target_user.verified_at,
        "is_suspended": target_user.is_suspended,
    }
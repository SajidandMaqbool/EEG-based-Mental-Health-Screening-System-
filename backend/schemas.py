from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel

# User Response schema mein yeh naye fields add karein:
class UserResponse(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    verification_status: Optional[str] = "pending"
    license_file_path: Optional[str] = None
    pmdc_number: Optional[str] = None
    license_expiry_date: Optional[date] = None
    rejection_reason: Optional[str] = None
    verified_by: Optional[int] = None
    verified_at: Optional[datetime] = None
    is_suspended: bool = False

    class Config:
        from_attributes = True


# Admin Approve / Reject / Suspend request schema:
class UserVerificationUpdate(BaseModel):
    status: str  # Approved, Rejected, Suspended
    rejection_reason: Optional[str] = None
"""Central settings, read from environment variables / .env (see .env.example)."""
import os
import secrets

from dotenv import load_dotenv

load_dotenv()

ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()
IS_PRODUCTION = ENVIRONMENT == "production"

SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
if not SECRET_KEY:
    if IS_PRODUCTION:
        raise RuntimeError("SECRET_KEY must be set when ENVIRONMENT=production.")
    SECRET_KEY = secrets.token_urlsafe(48)
    print("WARNING: SECRET_KEY not set. Using a temporary key; logins reset when the server restarts.")


def _csv(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


# Only these addresses may create an admin account.
ADMIN_EMAILS = {email.lower() for email in _csv("ADMIN_EMAILS")}

FRONTEND_ORIGINS = _csv("FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")

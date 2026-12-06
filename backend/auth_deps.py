"""
Firebase Admin authentication dependency for FastAPI.

Usage in protected endpoints:
    from auth_deps import get_current_uid

    @app.get("/api/protected-resource")
    async def protected(uid: str = Depends(get_current_uid)):
        ...
"""
import os
import json
import base64
import pathlib
import firebase_admin
from firebase_admin import credentials, auth as firebase_auth
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

# ── Initialise Firebase Admin (once) ──────────────────────────────────────────
_here = pathlib.Path(__file__).parent

_firebase_initialized = False

def _init_firebase():
    global _firebase_initialized
    if _firebase_initialized or firebase_admin._apps:
        return

    # Option 1: service-account JSON file next to this file
    key_path = _here / "serviceAccountKey.json"
    if key_path.exists():
        cred = credentials.Certificate(str(key_path))
        firebase_admin.initialize_app(cred)
        _firebase_initialized = True
        print("[Firebase Admin] Initialized from serviceAccountKey.json")
        return

    # Option 2: GOOGLE_APPLICATION_CREDENTIALS env var (for Cloud Run / GCP)
    gac = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if gac and pathlib.Path(gac).exists():
        cred = credentials.ApplicationDefault()
        firebase_admin.initialize_app(cred)
        _firebase_initialized = True
        print("[Firebase Admin] Initialized from GOOGLE_APPLICATION_CREDENTIALS")
        return

    # Option 3: FIREBASE_SERVICE_ACCOUNT_JSON env var (raw JSON or base64 for Render)
    sa_raw = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    if sa_raw:
        try:
            if not sa_raw.startswith("{"):
                sa_raw = base64.b64decode(sa_raw).decode("utf-8")
            sa_info = json.loads(sa_raw)
            cred = credentials.Certificate(sa_info)
            firebase_admin.initialize_app(cred)
            _firebase_initialized = True
            print("[Firebase Admin] Initialized from FIREBASE_SERVICE_ACCOUNT_JSON")
            return
        except Exception as e:
            print(f"[Firebase Admin] Failed parsing FIREBASE_SERVICE_ACCOUNT_JSON: {e}")

    print("[Firebase Admin] WARNING: No credentials found — token verification disabled")

# Run on module load
_init_firebase()

# ── Bearer token extractor ─────────────────────────────────────────────────────
_bearer = HTTPBearer(auto_error=False)


async def get_current_uid(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    """
    FastAPI dependency that verifies a Firebase ID token from the
    Authorization: Bearer <token> header and returns the verified UID.

    Raises HTTP 401 if the token is missing, expired, or invalid.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header",
        )
    try:
        decoded = firebase_auth.verify_id_token(credentials.credentials)
        return decoded["uid"]
    except firebase_auth.ExpiredIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired. Please sign in again.",
        )
    except firebase_auth.InvalidIdTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication failed: {str(e)}",
        )


async def get_optional_uid(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str | None:
    """
    Like get_current_uid but returns None instead of raising if no token
    is present. Useful for endpoints that work for both authenticated and
    anonymous users.
    """
    if not credentials:
        return None
    try:
        decoded = firebase_auth.verify_id_token(credentials.credentials)
        return decoded["uid"]
    except Exception:
        return None


# ── Administrator Authorization Dependency ────────────────────────────────────
ADMIN_EMAILS = [
    email.strip().lower()
    for email in os.getenv("ADMIN_EMAILS", "admin@finsight.com,praveen@finsight.com,bpraveen@gmail.com").split(",")
    if email.strip()
]
_DEFAULT_DEV_ADMIN_KEY = "finsight-telemetry-admin-secret-2026"
_IS_PROD = (
    os.getenv("RENDER", "").lower() == "true"
    or os.getenv("ENVIRONMENT", "").lower() == "production"
)
ADMIN_SECRET_KEY = os.getenv(
    "ADMIN_SECRET_KEY", "" if _IS_PROD else _DEFAULT_DEV_ADMIN_KEY
)


async def get_admin_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict:
    """
    Verifies that the requester is an authorized administrator.
    Accepts:
    1. X-Admin-Key matching ADMIN_SECRET_KEY.
    2. Valid Firebase ID token with custom claim 'admin': True or email in ADMIN_EMAILS.
    Raises 401 if unauthenticated, 403 if unauthorized.
    """
    # 1. Check custom service key header
    header_key = request.headers.get("x-admin-key")
    if ADMIN_SECRET_KEY and header_key and header_key == ADMIN_SECRET_KEY:
        return {"uid": "admin-system", "email": "admin@finsight.internal", "role": "admin"}

    # 2. Check Bearer token
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header or Admin Key",
        )

    try:
        decoded = firebase_auth.verify_id_token(credentials.credentials)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired admin token: {str(e)}",
        )

    # 3. Check admin role / email
    is_admin = (
        decoded.get("admin") is True
        or decoded.get("role") == "admin"
        or decoded.get("email", "").lower() in ADMIN_EMAILS
        or os.getenv("TELEMETRY_ALLOW_DEV_ADMIN", "false").lower() == "true"
    )

    if not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: User does not possess administrator privileges",
        )

    return decoded

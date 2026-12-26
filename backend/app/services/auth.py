import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.config.settings import settings
from backend.app.database import crud
from backend.app.database.session import get_db
from backend.app.models.evaluation import (
    AuthSessionModel,
    UserModel,
    utcnow_naive,
)

logger = logging.getLogger(__name__)

_bearer_scheme = HTTPBearer(auto_error=False)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DEMO_USER_EMAIL = "demo@orato.ai"
DEMO_USER_NAME = "Demo Speaker"

_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def is_valid_email(email: str) -> bool:
    return bool(_EMAIL_RE.match(normalize_email(email)))


def validate_password_strength(password: str) -> Optional[str]:
    if not password or len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password):
        return "Password must include at least one letter."
    if not re.search(r"\d", password):
        return "Password must include at least one number."
    return None


def hash_password(password: str) -> str:
    """Hashes a password using stdlib memory-hard scrypt with a random 16-byte salt."""
    salt = os.urandom(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifies a plaintext password against a stored scrypt hash in constant time."""
    if not stored_hash or not password:
        return False
    try:
        parts = stored_hash.split("$")
        if len(parts) != 6 or parts[0] != "scrypt":
            return False
        n, r, p = int(parts[1]), int(parts[2]), int(parts[3])
        salt = bytes.fromhex(parts[4])
        expected = bytes.fromhex(parts[5])
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=len(expected),
        )
        return hmac.compare_digest(derived, expected)
    except Exception:
        return False


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode((encoded + padding).encode("ascii"))


def _sign(data: bytes) -> bytes:
    key = settings.SECRET_KEY.encode("utf-8")
    return hmac.new(key, data, hashlib.sha256).digest()


def create_access_token(user: UserModel, jti: str) -> Tuple[str, datetime]:
    """Creates a signed HMAC-SHA256 bearer token with expiration and unique session ID."""
    now = datetime.now(timezone.utc)
    hours = max(1, int(settings.AUTH_TOKEN_EXPIRE_HOURS or 72))
    exp = now + timedelta(hours=hours)
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user.id,
        "jti": jti,
        "email": user.email,
        "demo": bool(user.is_demo),
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig_b64 = _b64url_encode(_sign(signing_input))
    return f"{h_b64}.{p_b64}.{sig_b64}", exp.replace(tzinfo=None)


def decode_access_token(token: str) -> Optional[dict]:
    """Validates token format, HMAC signature, and expiration timestamp."""
    if not token:
        return None
    parts = token.strip().split(".")
    if len(parts) != 3:
        return None
    signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
    try:
        actual_sig = _b64url_decode(parts[2])
        expected_sig = _sign(signing_input)
        if not hmac.compare_digest(actual_sig, expected_sig):
            return None
        payload = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
        exp = int(payload.get("exp", 0))
        if exp <= int(datetime.now(timezone.utc).timestamp()):
            return None
        if not payload.get("sub") or not payload.get("jti"):
            return None
        return payload
    except Exception:
        return None


async def issue_user_session(db: AsyncSession, user: UserModel) -> Tuple[str, str, datetime]:
    """Creates a persisted session row and returns (token, jti, expires_at_naive)."""
    jti = secrets.token_hex(24)
    token, expires_at = create_access_token(user, jti)
    session_row = AuthSessionModel(
        jti=jti,
        user_id=user.id,
        expires_at=expires_at,
    )
    user.last_login_at = utcnow_naive()
    await crud.create_auth_session(db, session_row)
    return token, jti, expires_at


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> UserModel:
    """Authenticates the caller via Bearer token and verifies active server-side session."""
    if not credentials or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    payload = decode_access_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please log in again.",
        )
    session_row = await crud.get_active_auth_session(db, payload["jti"])
    if not session_row or session_row.user_id != payload["sub"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is no longer active. Please log in again.",
        )
    user = await crud.get_user_by_id(db, payload["sub"])
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found. Please log in again.",
        )
    return user


async def get_current_jti(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> Optional[str]:
    if not credentials or credentials.scheme.lower() != "bearer":
        return None
    payload = decode_access_token(credentials.credentials)
    return payload.get("jti") if payload else None


async def ensure_demo_user(db: AsyncSession) -> UserModel:
    """
    Creates/returns the isolated demo workspace user with a clean empty state.
    Demo users can create new evaluations strictly inside this isolated account;
    destructive deletions remain restricted. Never exposes or modifies registered users' data.
    """
    demo = await crud.get_user_by_email(db, DEMO_USER_EMAIL)
    if demo is None:
        demo = UserModel(
            id="demo-user-orato",
            full_name=DEMO_USER_NAME,
            email=DEMO_USER_EMAIL,
            # Unguessable random password hash so Demo cannot be accessed via password login
            password_hash=hash_password(secrets.token_urlsafe(32)),
            is_demo=True,
        )
        await crud.create_user(db, demo)
    return demo

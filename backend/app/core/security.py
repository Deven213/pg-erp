"""Password hashing and tokens.

- Passwords: Argon2id (new hashes); bcrypt hashes are also accepted so existing users can still log in.
- Access token: short-lived HS256 JWT with the user id, business (tenant) id and role names.
- Refresh token: random opaque string; only its SHA-256 hash is stored, so a database leak can't reuse it.
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from pwdlib.hashers.bcrypt import BcryptHasher

from app.core.config import get_settings

_password_hash = PasswordHash((Argon2Hasher(), BcryptHasher()))
# Verified against when the email is unknown, so response time doesn't reveal which emails exist.
_DUMMY_HASH = _password_hash.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        _password_hash.verify(password, _DUMMY_HASH)
        return False
    try:
        return _password_hash.verify(password, password_hash)
    except Exception:  # unknown/corrupt hash format
        return False


def _now() -> datetime:
    return datetime.now(UTC)


def create_access_token(*, user_id: uuid.UUID, tenant_id: uuid.UUID | None, roles: list[str]) -> tuple[str, int]:
    settings = get_settings()
    expires_in = settings.access_token_minutes * 60
    now = _now()
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "tenant_id": str(tenant_id) if tenant_id else None,
        "roles": roles,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm)
    return token, expires_in


def decode_access_token(token: str) -> dict[str, Any]:
    """Raises jwt.PyJWTError if the token is invalid, expired, or not an access token."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "exp", "type"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("not an access token")
    return payload


def new_refresh_token() -> tuple[str, str, datetime]:
    """Returns (token for the client, hash to store, expiry)."""
    token = secrets.token_urlsafe(48)  # 64 chars — inside RefreshRequest's 20–256 limit
    expires = _now() + timedelta(days=get_settings().refresh_token_days)
    return token, hash_refresh_token(token), expires


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

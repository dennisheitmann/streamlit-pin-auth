"""
Signed session tokens stored in a browser cookie.
Token format: base64url(payload).base64url(HMAC-SHA256 signature)
The payload contains only the email, issue time, expiry, and a random id.
No server-side storage is needed, so sessions survive restarts.
"""

import base64
import hashlib
import hmac
import json
import secrets
import time

from settings import APP_SLUG, SESSION_SECRET
from auth.allowlist import is_allowed, normalize_email

COOKIE_NAME = f"{APP_SLUG}_session"
SESSION_TTL_SECONDS = 5 * 24 * 3600
REFRESH_THRESHOLD_SECONDS = 2 * 24 * 3600


def _secret() -> bytes:
    value = SESSION_SECRET
    if not value:
        raise RuntimeError("SESSION_SECRET environment variable is not set")
    return value.encode("utf-8")


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: bytes) -> bytes:
    return hmac.new(_secret(), payload, hashlib.sha256).digest()


def issue_token(email: str, now: float | None = None) -> str:
    now = time.time() if now is None else now
    payload = json.dumps(
        {
            "email": normalize_email(email),
            "iat": int(now),
            "exp": int(now) + SESSION_TTL_SECONDS,
            "sid": secrets.token_urlsafe(16),
        },
        separators=(",", ":"),
    ).encode("utf-8")
    return f"{_b64encode(payload)}.{_b64encode(_sign(payload))}"


def validate_token(token: str | None, now: float | None = None) -> dict | None:
    """Return the session data if the token is authentic, unexpired, and the email is still allowlisted."""
    if not token or "." not in token:
        return None
    now = time.time() if now is None else now
    try:
        payload_part, sig_part = token.split(".", 1)
        payload = _b64decode(payload_part)
        signature = _b64decode(sig_part)
        if not hmac.compare_digest(signature, _sign(payload)):
            return None
        data = json.loads(payload.decode("utf-8"))
    except (ValueError, TypeError, UnicodeDecodeError):
        return None

    # A signed payload should always be a JSON object with these fields. Check anyway.
    if not isinstance(data, dict):
        return None
    exp = data.get("exp")
    email = data.get("email")
    if not isinstance(exp, (int, float)) or not isinstance(email, str):
        return None

    if now > exp:
        return None
    if not is_allowed(email):
        return None
    return data


def needs_refresh(data: dict, now: float | None = None) -> bool:
    """True when less than the refresh threshold remains, so the caller should reissue the cookie."""
    now = time.time() if now is None else now
    return data["exp"] - now < REFRESH_THRESHOLD_SECONDS
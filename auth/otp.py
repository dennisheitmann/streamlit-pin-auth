"""
One-time login codes (6 digits), stored only as HMAC hashes in memory.
Storage is in memory for now: a restart clears pending codes.
"""

import hashlib
import hmac
import logging
import secrets
import threading
import time
from dataclasses import dataclass

from auth.allowlist import is_allowed, normalize_email
from settings import OTP_SECRET

log = logging.getLogger(__name__)

CODE_TTL_SECONDS = 10 * 60
RESEND_COOLDOWN_SECONDS = 60
MAX_ATTEMPTS = 5

_lock = threading.Lock()
_codes: dict[str, "_PendingCode"] = {}


@dataclass
class _PendingCode:
    code_hash: str
    expires_at: float
    attempts: int = 0
    issued_at: float = 0.0


def _secret() -> bytes:
    value = OTP_SECRET
    if not value:
        raise RuntimeError("OTP_SECRET environment variable is not set")
    return value.encode("utf-8")


def _hash(email: str, code: str) -> str:
    return hmac.new(_secret(), f"{email}:{code}".encode("utf-8"), hashlib.sha256).hexdigest()


def mask_email(email: str) -> str:
    """Partially hide an address so logs don't store full emails."""
    local, _, domain = email.partition("@")
    return f"{local[:2]}***@{domain}"


def request_code(email: str) -> str | None:
    """
    Create a new code for an allowlisted email.
    Returns the plaintext code so the caller can send it, or None if no mail should be sent.
    The caller must show the same message either way.
    """
    email = normalize_email(email)
    if not is_allowed(email):
        log.info("Code request ignored: address not on allowlist (%s)", mask_email(email))
        return None

    now = time.time()
    with _lock:
        existing = _codes.get(email)
        if existing and now - existing.issued_at < RESEND_COOLDOWN_SECONDS:
            log.info("Code request ignored: resend cooldown active (%s)", mask_email(email))
            return None

        code = f"{secrets.randbelow(1_000_000):06d}"
        _codes[email] = _PendingCode(
            code_hash=_hash(email, code),
            expires_at=now + CODE_TTL_SECONDS,
            issued_at=now,
        )
    return code


def verify_code(email: str, code: str) -> bool:
    """Check a code. A code is single-use and is deleted on success or after too many attempts."""
    email = normalize_email(email)
    code = code.strip()
    if not is_allowed(email) or not (code.isascii() and code.isdigit()) or len(code) != 6:
        return False

    now = time.time()
    with _lock:
        pending = _codes.get(email)
        if pending is None or now > pending.expires_at:
            _codes.pop(email, None)
            return False

        pending.attempts += 1
        if pending.attempts > MAX_ATTEMPTS:
            _codes.pop(email, None)
            return False

        if hmac.compare_digest(pending.code_hash, _hash(email, code)):
            _codes.pop(email, None)
            return True
        return False
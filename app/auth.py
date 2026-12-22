"""Secure authentication utilities using standard-library scrypt hashing."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_DKLEN = 64


def hash_password(password: str) -> tuple[str, str]:
    """Return (hex_hash, hex_salt) using memory-hard scrypt KDF."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_DKLEN,
    )
    return digest.hex(), salt.hex()


def verify_password(password: str, stored_hash_hex: str, stored_salt_hex: str) -> bool:
    """Verify password against stored scrypt hash using constant-time comparison."""
    try:
        salt = bytes.fromhex(stored_salt_hex)
        expected = bytes.fromhex(stored_hash_hex)
    except ValueError:
        return False
    computed = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=len(expected),
    )
    return hmac.compare_digest(computed, expected)


def validate_email(email: str) -> tuple[bool, str]:
    cleaned = email.strip().lower()
    if not cleaned:
        return False, "Email address is required."
    if not _EMAIL_RE.match(cleaned):
        return False, "Please enter a valid email address."
    return True, cleaned


def evaluate_password_strength(password: str) -> tuple[int, str, str]:
    """Return (score 0..4, label, hex_color)."""
    if not password:
        return 0, "", "#64748B"
    score = 0
    if len(password) >= 8:
        score += 1
    if any(c.islower() for c in password) and any(c.isupper() for c in password):
        score += 1
    if any(c.isdigit() for c in password):
        score += 1
    if any(not c.isalnum() for c in password) or len(password) >= 12:
        score += 1

    if len(password) < 6:
        return 1, "Too short", "#F43F5E"
    if score <= 1:
        return 1, "Weak", "#F43F5E"
    if score == 2:
        return 2, "Fair", "#F59E0B"
    if score == 3:
        return 3, "Good", "#10B981"
    return 4, "Strong", "#06B6D4"


def validate_password(password: str) -> tuple[bool, str]:
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(c.isalpha() for c in password):
        return False, "Password must contain at least one letter."
    if not any(c.isdigit() for c in password):
        return False, "Password must contain at least one number."
    return True, ""

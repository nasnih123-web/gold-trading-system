"""TOTP multi-factor authentication (RFC 6238: HMAC-SHA1, 30-second steps, 6 digits) - Increment 9.

Implemented with the standard library (hmac, hashlib, base64). The shared secret is encrypted at rest with Fernet
(AES-128-CBC + HMAC-SHA256, `cryptography`) under GTS_DATA_ENCRYPTION_KEY; without that key MFA cannot be set up.
A code is accepted for the current step +/- 1 (clock drift) and only for a step newer than the last accepted one,
so a captured code cannot be replayed.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

STEP = 30
DIGITS = 6


class MfaUnavailable(RuntimeError):
    pass


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _key(secret_b32: str) -> bytes:
    return base64.b32decode(secret_b32 + "=" * (-len(secret_b32) % 8), casefold=True)


def code_at(secret_b32: str, step: int) -> str:
    mac = hmac.new(_key(secret_b32), struct.pack(">Q", step), hashlib.sha1).digest()
    off = mac[-1] & 0x0F
    val = struct.unpack(">I", mac[off:off + 4])[0] & 0x7FFFFFFF
    return str(val % 10**DIGITS).zfill(DIGITS)


def current_step(now: float | None = None) -> int:
    return int((time.time() if now is None else now) // STEP)


def verify(secret_b32: str, code: str, last_step: int | None, now: float | None = None) -> int | None:
    """Return the matched step (store it as the new last step) or None."""
    code = (code or "").strip().replace(" ", "")
    if len(code) != DIGITS or not code.isdigit():
        return None
    cur = current_step(now)
    for step in (cur - 1, cur, cur + 1):
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(code_at(secret_b32, step), code):
            return step
    return None


def otpauth_uri(secret_b32: str, account: str, issuer: str = "Gold Trading System") -> str:
    return (f"otpauth://totp/{quote(issuer)}:{quote(account)}?secret={secret_b32}&issuer={quote(issuer)}"
            f"&algorithm=SHA1&digits={DIGITS}&period={STEP}")


def _fernet(key: str):  # type: ignore[no-untyped-def]
    if not key:
        raise MfaUnavailable("MFA needs GTS_DATA_ENCRYPTION_KEY (a Fernet key) to encrypt TOTP secrets at rest")
    from cryptography.fernet import Fernet

    try:
        return Fernet(key.encode())
    except (ValueError, TypeError) as e:
        raise MfaUnavailable("GTS_DATA_ENCRYPTION_KEY is not a valid Fernet key") from e


def encrypt(secret_b32: str, key: str) -> str:
    return str(_fernet(key).encrypt(secret_b32.encode()).decode())


def decrypt(token: str, key: str) -> str:
    return str(_fernet(key).decrypt(token.encode()).decode())

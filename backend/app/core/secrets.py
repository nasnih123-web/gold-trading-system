"""Secret storage. Secrets (API keys, bot tokens, broker passwords) live in the OS keychain
(Windows Credential Manager via `keyring`), never in the database, never in logs, never in Git.

Lookup order for reading: OS keychain, then (LOCAL MODE ONLY) an environment variable GTS_<NAME>. In cloud mode the
environment fallback is disabled (Increment 9): one server-wide variable would otherwise hand the same API key to
every tenant. Cloud secrets must be stored per user.
The API only ever reports whether a secret is configured - it never returns a value.
GTS_SECRET_BACKEND=memory selects a process-local store (tests).
GTS_SECRET_BACKEND=database (cloud, Increment 9) stores each user's secrets Fernet-encrypted with
GTS_DATA_ENCRYPTION_KEY in table user_secrets; without the key nothing can be stored or read (fail closed).
"""

from __future__ import annotations

import os
from typing import Literal

SERVICE = "gold-trading-system"
SecretName = Literal["openrouter_api_key", "groq_api_key", "telegram_bot_token", "mt5_password", "iran_provider_api_key",
                     "twelvedata_api_key", "oanda_api_token", "navasan_api_key", "calendar_api_key"]
NAMES: tuple[str, ...] = ("openrouter_api_key", "groq_api_key", "telegram_bot_token", "mt5_password", "iran_provider_api_key",
                          "twelvedata_api_key", "oanda_api_token", "navasan_api_key", "calendar_api_key")

_memory: dict[str, str] = {}


class SecretStoreUnavailable(RuntimeError):
    pass


def _backend() -> str:
    return os.environ.get("GTS_SECRET_BACKEND", "keyring")


def _key(user_key: str, name: str) -> str:
    return f"{user_key}:{name}"


def get_secret(name: str, user_key: str = "owner") -> str | None:
    if name not in NAMES:
        raise KeyError(name)
    val: str | None = None
    if _backend() == "memory":
        val = _memory.get(_key(user_key, name))
    elif _backend() == "database":
        val = _db_get(user_key, name)
    else:
        try:
            import keyring

            val = keyring.get_password(SERVICE, _key(user_key, name))
        except Exception:  # noqa: BLE001 - no keychain backend: fall through to env
            val = None
    if val:
        return val
    if _env_fallback_allowed():
        return os.environ.get(f"GTS_{name.upper()}") or None
    return None


def _env_fallback_allowed() -> bool:
    from app.core.config import get_settings

    return get_settings().deployment_mode == "local"


def stored_in_keychain(name: str, user_key: str = "owner") -> bool:
    """True only when the secret is held by the OS keychain (not an environment variable, not the memory backend)."""
    if name not in NAMES or _backend() != "keyring":
        return False
    try:
        import keyring

        return bool(keyring.get_password(SERVICE, _key(user_key, name)))
    except Exception:  # noqa: BLE001 - no keychain backend
        return False


def set_secret(name: str, value: str, user_key: str = "owner") -> None:
    if name not in NAMES:
        raise KeyError(name)
    if _backend() == "memory":
        _memory[_key(user_key, name)] = value
        return
    if _backend() == "database":
        _db_set(user_key, name, value)
        return
    try:
        import keyring

        keyring.set_password(SERVICE, _key(user_key, name), value)
    except Exception as exc:  # noqa: BLE001
        raise SecretStoreUnavailable(f"OS keychain unavailable ({type(exc).__name__}); set GTS_{name.upper()} instead") from exc


def delete_secret(name: str, user_key: str = "owner") -> None:
    if name not in NAMES:
        raise KeyError(name)
    if _backend() == "memory":
        _memory.pop(_key(user_key, name), None)
        return
    if _backend() == "database":
        _db_set(user_key, name, None)
        return
    try:
        import keyring

        keyring.delete_password(SERVICE, _key(user_key, name))
    except Exception:  # noqa: BLE001, S110 - already absent or no backend
        pass


def status(user_key: str = "owner") -> dict[str, bool]:
    return {n: bool(get_secret(n, user_key)) for n in NAMES}


# ---------------------------------------------------------------------------------------------- database backend (cloud)
def _fernet():  # type: ignore[no-untyped-def]
    from app.core.config import get_settings

    key = get_settings().data_encryption_key
    if not key:
        raise SecretStoreUnavailable("GTS_SECRET_BACKEND=database needs GTS_DATA_ENCRYPTION_KEY (a Fernet key)")
    from cryptography.fernet import Fernet

    return Fernet(key.encode())


def _db_get(user_key: str, name: str) -> str | None:
    from sqlalchemy.orm import Session

    from app.database.session import get_engine
    from app.models import UserSecret

    with Session(get_engine()) as s:
        row = s.get(UserSecret, (user_key, name))
        if row is None:
            return None
        return str(_fernet().decrypt(row.value_enc.encode()).decode())


def _db_set(user_key: str, name: str, value: str | None) -> None:
    from sqlalchemy.orm import Session

    from app.database.session import get_engine
    from app.models import UserSecret

    f = _fernet() if value is not None else None
    with Session(get_engine()) as s:
        row = s.get(UserSecret, (user_key, name))
        if value is None:
            if row is not None:
                s.delete(row)
        elif row is None:
            s.add(UserSecret(user_key=user_key, name=name, value_enc=f.encrypt(value.encode()).decode()))  # type: ignore[union-attr]
        else:
            row.value_enc = f.encrypt(value.encode()).decode()  # type: ignore[union-attr]
        s.commit()

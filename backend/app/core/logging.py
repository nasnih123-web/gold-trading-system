"""Logging with secret redaction."""

from __future__ import annotations

import logging
import re

_SECRET_PATTERNS = [
    re.compile(r"(?i)(bearer)(\s+)([A-Za-z0-9._~+/=-]{8,})"),
    re.compile(r"(?i)(token|api[_-]?key|password|passwd|secret|totp|otp_code|authorization|x-gts-token)(\"?'?\s*[:=]\s*\"?'?)([^\s\",']+)"),
    re.compile(r"(?i)(otpauth://\S*?secret=)()([A-Z2-7]+)"),
]


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = str(record.getMessage())
        for pat in _SECRET_PATTERNS:
            msg = pat.sub(lambda m: f"{m.group(1)}{m.group(2)}***", msg)
        record.msg, record.args = msg, ()
        return True


def redact(text: str) -> str:
    for pat in _SECRET_PATTERNS:
        text = pat.sub(lambda m: f"{m.group(1)}{m.group(2)}***", text)
    return text


def configure_logging() -> None:
    """Console logging when a console exists, plus a rotating file in GTS_DATA_DIR when that is set.

    The packaged Windows sidecar runs without a console (sys.stderr is None), so a StreamHandler alone
    would raise on the first log line.
    """
    import os
    import sys
    from logging.handlers import RotatingFileHandler

    handlers: list[logging.Handler] = []
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    data_dir = os.environ.get("GTS_DATA_DIR")
    if data_dir:
        try:
            os.makedirs(os.path.join(data_dir, "logs"), exist_ok=True)
            handlers.append(RotatingFileHandler(os.path.join(data_dir, "logs", "backend.log"),
                                                maxBytes=2_000_000, backupCount=3, encoding="utf-8"))
        except OSError:
            pass
    if not handlers:
        handlers.append(logging.NullHandler())
    for h in handlers:
        h.addFilter(RedactingFilter())
    logging.basicConfig(level=logging.INFO, handlers=handlers, force=True)

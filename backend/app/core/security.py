"""Local API authentication.

The desktop shell generates a random token at launch and passes it to both the backend
process (env GTS_LOCAL_API_TOKEN) and the WebView (via a Tauri command). Every request except
/api/v1/health/live must present it in the `X-GTS-Token` header. Comparison is constant-time.
Fail closed: if no token is configured outside the test environment, requests are rejected.
"""

from __future__ import annotations

import hmac

from fastapi import Depends, Header, HTTPException, status

from app.core.config import Settings, get_settings


def require_local_token(
    x_gts_token: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    expected = settings.local_api_token
    if not expected:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "API token not configured (fail closed).")
    if not x_gts_token or not hmac.compare_digest(x_gts_token.encode(), expected.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or missing local API token.")

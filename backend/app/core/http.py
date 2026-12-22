"""HTTP hardening middleware (Increment 9): security headers / CSP, TLS enforcement in cloud mode, request ids,
error reporting hook and in-process request metrics.

Pure ASGI middleware (no BaseHTTPMiddleware) so streaming responses and lifespan are unaffected.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections import Counter
from typing import Any

from app.core.config import Settings

log = logging.getLogger("gts.http")

# The web panel (served UI) policy mirrors the desktop shell's CSP in desktop/src-tauri/tauri.conf.json minus the
# Tauri IPC origins; API responses get a deny-everything policy (they are JSON, never rendered).
UI_CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
          "font-src 'self' data:; worker-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
          "form-action 'self'; frame-ancestors 'none'")
API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
PUBLIC_PROBES = ("/api/v1/health/live", "/api/v1/health/ready")

METRICS: Counter[str] = Counter()
_mlock = threading.Lock()


def _count(key: str) -> None:
    with _mlock:
        METRICS[key] += 1


def report_error(settings: Settings, payload: dict[str, Any]) -> None:
    """Error-reporting hook. Always logs (redacted by the logging filter). When GTS_ERROR_WEBHOOK_URL is set, posts the
    same minimal payload (exception type, method, route template, request id, time) - never bodies, headers or values."""
    log.error("unhandled error %s", json.dumps(payload, sort_keys=True))
    if settings.error_webhook_url:
        try:
            import httpx

            httpx.post(settings.error_webhook_url, json=payload, timeout=3.0)
        except Exception:  # noqa: BLE001 - reporting must never break the request path
            log.warning("error webhook unreachable")


class SecurityMiddleware:
    def __init__(self, app: Any, settings: Settings) -> None:
        self.app, self.settings = app, settings

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        s = self.settings
        path: str = scope.get("path", "")
        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        rid = headers.get("x-request-id", "")[:64] or uuid.uuid4().hex
        scheme = scope.get("scheme", "http")
        if s.trust_proxy_headers and headers.get("x-forwarded-proto"):
            scheme = headers["x-forwarded-proto"].split(",")[0].strip()
        cloud = s.deployment_mode == "cloud"
        if cloud and s.require_tls and scheme != "https" and path not in PUBLIC_PROBES:
            _count("tls_refused")
            body = json.dumps({"detail": "TLS_REQUIRED: use https"}).encode()
            await send({"type": "http.response.start", "status": 400, "headers": [
                (b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()),
                (b"x-request-id", rid.encode())]})
            await send({"type": "http.response.body", "body": body})
            return
        is_api = path.startswith("/api/")

        async def send_wrapper(message: dict) -> None:
            if message["type"] == "http.response.start":
                h = list(message.get("headers", []))
                present = {k.decode().lower() for k, _ in h}

                def add(k: str, v: str) -> None:
                    if k not in present:
                        h.append((k.encode(), v.encode()))

                add("x-content-type-options", "nosniff")
                add("x-frame-options", "DENY")
                add("referrer-policy", "no-referrer")
                add("permissions-policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()")
                add("cross-origin-opener-policy", "same-origin")
                add("cross-origin-resource-policy", "same-origin")
                add("content-security-policy", API_CSP if is_api else UI_CSP)
                add("x-request-id", rid)
                if is_api:
                    add("cache-control", "no-store")
                if cloud:
                    add("strict-transport-security", "max-age=31536000; includeSubDomains")
                message["headers"] = h
                _count(f"status_{int(message['status']) // 100}xx")
            await send(message)

        t0 = time.perf_counter()
        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:
            _count("unhandled_errors")
            route = scope.get("route")
            report_error(s, {"type": type(exc).__name__, "method": scope.get("method"),
                             "route": getattr(route, "path", None) or path[:120], "request_id": rid,
                             "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
            raise
        finally:
            _count("requests")
            with _mlock:
                METRICS["latency_ms_total"] += int((time.perf_counter() - t0) * 1000)

"""Telegram notifier (Bot API sendMessage). NOT_CONFIGURED until the owner stores a bot token (OS keychain) and a
chat id (Settings -> Telegram). Outbound only: this build does not accept commands from Telegram (an inbound
emergency-stop command would need webhook authentication and replay protection - see THREAT_MODEL)."""

from __future__ import annotations

import httpx

API = "https://api.telegram.org"


class TelegramError(RuntimeError):
    pass


def send_message(token: str, chat_id: str, text: str, timeout_s: float = 10.0,
                 transport: httpx.BaseTransport | None = None) -> dict:
    if not token or not chat_id:
        raise TelegramError("NOT_CONFIGURED")
    with httpx.Client(timeout=timeout_s, transport=transport) as c:
        try:
            r = c.post(f"{API}/bot{token}/sendMessage", json={"chat_id": chat_id, "text": text[:4000],
                                                               "disable_web_page_preview": True})
        except httpx.HTTPError as exc:
            raise TelegramError(f"network: {type(exc).__name__}") from exc
    if r.status_code != 200:
        # never echo the URL (it contains the token)
        raise TelegramError(f"Telegram API HTTP {r.status_code}")
    return {"ok": True}

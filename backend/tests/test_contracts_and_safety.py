from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging import redact
from app.schemas.contracts import MarketData, Order, RiskConfiguration


def test_marketdata_normalizes_to_utc_and_uses_decimal():
    tehran = timezone(timedelta(hours=3, minutes=30))
    m = MarketData(
        instrument_id=uuid4(),
        symbol="XAUUSD",
        provider_id="x",
        bid=Decimal("1.1"),
        ask=Decimal("1.2"),
        event_timestamp=datetime(2026, 1, 1, 12, tzinfo=tehran),
        received_timestamp=datetime.now(UTC),
    )
    assert m.event_timestamp.utcoffset() == timedelta(0)
    assert isinstance(m.bid, Decimal)


def test_marketdata_rejects_naive_timestamp_and_crossed_quote():
    with pytest.raises(ValidationError):
        MarketData(
            instrument_id=uuid4(),
            symbol="X",
            provider_id="x",
            event_timestamp=datetime(2026, 1, 1),
            received_timestamp=datetime.now(UTC),
        )
    with pytest.raises(ValidationError):
        MarketData(
            instrument_id=uuid4(),
            symbol="X",
            provider_id="x",
            bid=Decimal(2),
            ask=Decimal(1),
            event_timestamp=datetime.now(UTC),
            received_timestamp=datetime.now(UTC),
        )


def test_order_requires_positive_volume_and_idempotency():
    with pytest.raises(ValidationError):
        Order(
            id=uuid4(),
            account_id=uuid4(),
            instrument_id=uuid4(),
            side="BUY",
            order_type="MARKET",
            volume=Decimal(0),
            idempotency_key="abcdefgh",
        )
    with pytest.raises(ValidationError):
        Order(
            id=uuid4(),
            account_id=uuid4(),
            instrument_id=uuid4(),
            side="BUY",
            order_type="MARKET",
            volume=Decimal("0.01"),
            idempotency_key="x",
        )


def test_risk_default_incomplete():
    assert RiskConfiguration().is_complete() is False


def test_settings_refuse_public_bind_in_local_mode():
    with pytest.raises(ValidationError):
        Settings(deployment_mode="local", api_host="0.0.0.0")


def test_settings_refuse_trading_enabled():
    with pytest.raises(ValidationError):
        Settings(trading_enabled=True)


def test_redaction():
    assert "abc123" not in redact("api_key=abc123 token: xyz")


def test_no_order_routing_code_exists():
    """Static guard: no module may import MetaTrader5 or call order_send in Phase 0."""
    import pathlib

    root = pathlib.Path(__file__).resolve().parents[1] / "app"
    for p in root.rglob("*.py"):
        src = p.read_text("utf-8")
        assert "import MetaTrader5" not in src, p
        assert "order_send(" not in src, p

from datetime import datetime, timezone

from app.schemas.trading import Signal
from app.services.alpaca_client import AlpacaClientError
from app.services.paper_trading import PaperTradingService


def _setup_valid_client(service, monkeypatch, positions=None):
    monkeypatch.setattr(service.client, "get_account", lambda: {"cash": "100000.00", "equity": "100000.00", "trading_blocked": False})
    monkeypatch.setattr(service.client, "get_positions", lambda: positions or [])
    monkeypatch.setattr(service.client, "get_market_data", lambda *args, **kwargs: [{"symbol": "AAPL", "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "timestamp": datetime.now(timezone.utc).isoformat()}])


def test_paper_trading_service_reports_broker_accepted(monkeypatch):
    service = PaperTradingService()
    _setup_valid_client(service, monkeypatch)
    monkeypatch.setattr(service.client, "submit_order", lambda **kwargs: {"id": "paper-1", "status": "accepted", **kwargs})
    signal = Signal(symbol="AAPL", direction="buy", confidence=0.9, rationale="Bullish")
    result = service.submit_order_from_signal(signal, 5, 100.0)
    assert result["accepted"] is True
    assert result["status"] == "ACCEPTED"


def test_pending_new_and_new_are_distinct_order_states(monkeypatch):
    service = PaperTradingService()
    _setup_valid_client(service, monkeypatch)
    statuses = iter(("pending_new", "new"))
    monkeypatch.setattr(service.client, "submit_order", lambda **kwargs: {"id": "paper-1", "status": next(statuses)})
    signal = Signal(symbol="AAPL", direction="buy", confidence=0.9, rationale="Bullish")
    first = service.submit_order_from_signal(signal, 1, 100)
    second = service.submit_order_from_signal(signal, 1, 100)
    assert first["status"] == "SUBMITTED"
    assert second["status"] == "ACCEPTED"


def test_account_failure_blocks_order(monkeypatch):
    service = PaperTradingService()
    monkeypatch.setattr(service.client, "get_account", lambda: (_ for _ in ()).throw(AlpacaClientError("offline")))
    result = service.submit_order_from_signal(Signal("AAPL", "buy", 0.9, "test"), 1, 100)
    assert result["status"] == "VALIDATION_FAILED"
    assert result["accepted"] is False


def test_positions_failure_blocks_order(monkeypatch):
    service = PaperTradingService()
    monkeypatch.setattr(service.client, "get_account", lambda: {"cash": "100000", "equity": "100000"})
    monkeypatch.setattr(service.client, "get_positions", lambda: (_ for _ in ()).throw(AlpacaClientError("offline")))
    result = service.submit_order_from_signal(Signal("AAPL", "buy", 0.9, "test"), 1, 100)
    assert result["status"] == "VALIDATION_FAILED"


def test_market_data_failure_blocks_order(monkeypatch):
    service = PaperTradingService()
    _setup_valid_client(service, monkeypatch)
    monkeypatch.setattr(service.client, "get_market_data", lambda *args, **kwargs: (_ for _ in ()).throw(AlpacaClientError("offline")))
    result = service.submit_order_from_signal(Signal("AAPL", "buy", 0.9, "test"), 1, 100)
    assert result["status"] == "VALIDATION_FAILED"


def test_submission_failure_is_not_reported_as_success(monkeypatch):
    service = PaperTradingService()
    _setup_valid_client(service, monkeypatch)
    monkeypatch.setattr(service.client, "submit_order", lambda **kwargs: (_ for _ in ()).throw(AlpacaClientError("rejected")))
    result = service.submit_order_from_signal(Signal("AAPL", "buy", 0.9, "test"), 1, 100)
    assert result["status"] == "SUBMISSION_FAILED"
    assert result["accepted"] is False


def test_unknown_submission_requires_reconciliation_and_is_not_retried(monkeypatch):
    service = PaperTradingService()
    _setup_valid_client(service, monkeypatch)
    calls = []

    # Exercise the service-level unknown outcome without issuing any network call.
    from app.services.alpaca_client import AlpacaSubmissionUnknown
    monkeypatch.setattr(service.client, "submit_order", lambda **kwargs: (calls.append(kwargs), (_ for _ in ()).throw(AlpacaSubmissionUnknown("response lost")))[1])
    result = service.submit_order_from_signal(Signal("AAPL", "buy", 0.9, "test"), 1, 100)
    assert result["status"] == "SUBMISSION_UNKNOWN"
    assert result["reconciliation_status"] == "RECONCILIATION_REQUIRED"
    assert result["automatic_retry"] is False
    assert len(calls) == 1


def test_sell_quantity_excess_is_risk_rejected(monkeypatch):
    service = PaperTradingService()
    _setup_valid_client(service, monkeypatch, [{"symbol": "AAPL", "market_value": "200", "qty": "2"}])
    result = service.submit_order_from_signal(Signal("AAPL", "sell", 0.9, "test"), 3, 100)
    assert result["status"] == "RISK_REJECTED"

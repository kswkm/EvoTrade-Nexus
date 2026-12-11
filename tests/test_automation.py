from app.services.automation import AutomationService
from types import SimpleNamespace
from uuid import uuid4


def test_automation_cycle_runs_for_valid_series(monkeypatch):
    from app.services import automation

    writes = []
    monkeypatch.setattr(automation, "save_market_bars", lambda **kwargs: writes.append(kwargs))
    monkeypatch.setattr(automation, "persist_strategy_version", lambda *args, **kwargs: {})
    monkeypatch.setattr(automation, "persist_trade_record", lambda *args, **kwargs: {})
    monkeypatch.setattr(automation, "persist_experiment_result", lambda *args, **kwargs: {})
    service = AutomationService()
    result = service.run_cycle("AAPL", [100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114])
    assert result["status"] == "ok"
    assert result["symbol"] == "AAPL"
    assert "approved" in result
    assert result["data_source"] == "provided_test_or_manual_input"
    assert writes == []


def test_automation_persists_provider_bars_with_asset_and_pit_context(monkeypatch):
    from app.services import automation

    writes = []
    monkeypatch.setattr(automation, "register_provider_asset", lambda **kwargs: SimpleNamespace(asset_id=uuid4()))
    monkeypatch.setattr(automation, "save_market_bars", lambda **kwargs: writes.append(kwargs))
    monkeypatch.setattr(automation, "persist_strategy_version", lambda *args, **kwargs: {})
    monkeypatch.setattr(automation, "persist_trade_record", lambda *args, **kwargs: {})
    monkeypatch.setattr(automation, "persist_experiment_result", lambda *args, **kwargs: {})
    service = AutomationService()
    monkeypatch.setattr(service.client, "get_asset", lambda symbol: {"id": "alpaca-id", "symbol": symbol, "exchange": "NASDAQ", "status": "active"})
    monkeypatch.setattr(service.client, "get_market_data", lambda *args, **kwargs: [
        {"symbol": "AAPL", "timestamp": f"2024-01-{day:02d}T00:00:00+00:00", "open": 100 + day, "high": 101 + day, "low": 99 + day, "close": 100 + day, "volume": 1000}
        for day in range(1, 16)
    ])

    result = service.run_cycle("AAPL")

    assert result["status"] == "ok"
    assert len(writes) == 1
    assert writes[0]["timeframe"] == "1Day"
    assert writes[0]["asset_id"]
    assert len(writes[0]["bars"]) == 15

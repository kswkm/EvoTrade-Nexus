from app.services.automation import AutomationService


def test_automation_cycle_runs_for_valid_series(monkeypatch):
    from app.services import automation

    writes = []
    monkeypatch.setattr(automation, "persist_market_bars", lambda *args, **kwargs: writes.append((args, kwargs)))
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

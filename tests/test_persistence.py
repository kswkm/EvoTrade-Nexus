import pytest

from app.services.persistence import PersistenceError, persist_market_bars


def test_database_write_failure_is_not_returned_as_success(monkeypatch):
    class BrokenSession:
        def merge(self, record): pass
        def commit(self): raise RuntimeError("write failed")
        def rollback(self): pass
        def close(self): pass

    monkeypatch.setattr("app.services.persistence.SessionLocal", BrokenSession)
    with pytest.raises(PersistenceError, match="market bar write failed"):
        persist_market_bars("AAPL", [{"symbol": "AAPL", "timestamp": "2024-01-01", "open": 1, "high": 1, "low": 1, "close": 1, "volume": 1}])

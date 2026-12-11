from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_historical_market_endpoint_returns_explicitly_mocked_bars(monkeypatch):
    from app.services.alpaca_client import AlpacaClient
    from app.services.market_repository import save_market_bars

    def bars(self, symbol, limit=30, timeframe="1Day"):
        return [{"symbol": symbol, "timestamp": f"2024-01-01T00:0{i}:00Z", "open": 100, "high": 101, "low": 99, "close": 100, "volume": 1000} for i in range(limit)]

    monkeypatch.setattr(AlpacaClient, "get_market_data", bars)
    monkeypatch.setattr("app.api.routes.market.save_market_bars", lambda *args, **kwargs: len(args[1]))
    response = client.post("/api/v1/market/historical", json={"symbol": "AAPL", "limit": 4})
    assert response.status_code == 200
    payload = response.json()
    assert payload["valid"] is True
    assert payload["count"] == 4


def test_market_data_failure_returns_service_unavailable(monkeypatch):
    from app.services.alpaca_client import AlpacaClient, AlpacaClientError

    monkeypatch.setattr(AlpacaClient, "get_market_data", lambda *args, **kwargs: (_ for _ in ()).throw(AlpacaClientError("offline")))
    response = client.post("/api/v1/market/historical", json={"symbol": "AAPL", "limit": 4})
    assert response.status_code == 503

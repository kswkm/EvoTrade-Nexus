import pytest
import sys
from types import ModuleType
from pydantic import ValidationError

from app.core.config import Settings
from app.services.alpaca_client import AlpacaClient, AlpacaClientError, AlpacaSubmissionUnknown


def test_live_alpaca_url_is_rejected():
    with pytest.raises(ValidationError):
        Settings(alpaca_base_url="https://api.alpaca.markets")


def test_paper_alpaca_url_is_allowed():
    settings = Settings(alpaca_base_url="https://paper-api.alpaca.markets")
    assert settings.alpaca_mode == "paper"


def test_missing_credentials_fail_account_request(monkeypatch):
    monkeypatch.setattr("app.services.alpaca_client.get_settings", lambda: Settings())
    with pytest.raises(AlpacaClientError, match="credentials"):
        AlpacaClient().get_account()


def test_market_data_failure_does_not_return_fabricated_bars(monkeypatch):
    from app.core.config import Settings

    monkeypatch.setattr("app.services.alpaca_client.get_settings", lambda: Settings(alpaca_api_key="key", alpaca_secret_key="secret"))

    alpaca = ModuleType("alpaca")
    data = ModuleType("alpaca.data")
    historical = ModuleType("alpaca.data.historical")

    class BrokenClient:
        def __init__(self, *args, **kwargs): pass
        def get_stock_bars(self, **kwargs): raise RuntimeError("network unavailable")

    historical.StockHistoricalDataClient = BrokenClient
    monkeypatch.setitem(sys.modules, "alpaca", alpaca)
    monkeypatch.setitem(sys.modules, "alpaca.data", data)
    monkeypatch.setitem(sys.modules, "alpaca.data.historical", historical)
    with pytest.raises(AlpacaClientError, match="market data request failed"):
        AlpacaClient().get_market_data("AAPL")


def test_empty_market_data_fails(monkeypatch):
    from app.core.config import Settings
    import sys
    from types import ModuleType

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        def get_stock_bars(self, **kwargs):
            return {}

    monkeypatch.setattr("app.services.alpaca_client.get_settings", lambda: Settings(alpaca_api_key="key", alpaca_secret_key="secret"))
    alpaca = ModuleType("alpaca")
    data = ModuleType("alpaca.data")
    historical = ModuleType("alpaca.data.historical")
    historical.StockHistoricalDataClient = Client
    monkeypatch.setitem(sys.modules, "alpaca", alpaca)
    monkeypatch.setitem(sys.modules, "alpaca.data", data)
    monkeypatch.setitem(sys.modules, "alpaca.data.historical", historical)
    with pytest.raises(AlpacaClientError, match="no market bars"):
        AlpacaClient().get_market_data("AAPL")


def test_order_response_timeout_is_submission_unknown(monkeypatch):
    from app.core.config import Settings
    import httpx

    monkeypatch.setattr("app.services.alpaca_client.get_settings", lambda: Settings(alpaca_api_key="key", alpaca_secret_key="secret"))
    monkeypatch.setattr("app.services.alpaca_client.httpx.post", lambda *args, **kwargs: (_ for _ in ()).throw(httpx.ReadTimeout("response lost")))
    with pytest.raises(AlpacaSubmissionUnknown):
        AlpacaClient().submit_order("AAPL", "buy", 1)

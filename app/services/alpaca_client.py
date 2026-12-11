from __future__ import annotations

from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import ALPACA_PAPER_BASE_URL, get_settings


class AlpacaClientError(RuntimeError):
    """An Alpaca operation failed or could not be trusted."""


class AlpacaSubmissionUnknown(AlpacaClientError):
    """The order request may have reached Alpaca, but its response was lost."""


class AlpacaClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.api_key = settings.alpaca_api_key
        self.secret_key = settings.alpaca_secret_key
        self.base_url = settings.alpaca_base_url.rstrip("/")
        self.mode = settings.alpaca_mode
        if self.mode != "paper" or self.base_url != ALPACA_PAPER_BASE_URL:
            raise ValueError("Alpaca client is restricted to Paper Trading")

    def _require_credentials(self) -> None:
        if not self.api_key or not self.secret_key:
            raise AlpacaClientError("Alpaca Paper Trading credentials are not configured")

    def _headers(self) -> dict[str, str]:
        self._require_credentials()
        return {
            "APCA-API-KEY-ID": self.api_key,
            "APCA-API-SECRET-KEY": self.secret_key,
            "Content-Type": "application/json",
        }

    @staticmethod
    def _request_error(operation: str, exc: Exception) -> AlpacaClientError:
        return AlpacaClientError(f"Alpaca {operation} failed: {exc}")

    def get_account(self) -> dict[str, Any]:
        try:
            response = httpx.get(f"{self.base_url}/v2/account", headers=self._headers(), timeout=15)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict) or "cash" not in data or "equity" not in data:
                raise AlpacaClientError("Alpaca account response is missing cash or equity")
            return data
        except AlpacaClientError:
            raise
        except Exception as exc:
            raise self._request_error("account request", exc) from exc

    def get_asset(self, symbol: str) -> dict[str, Any]:
        """Read Alpaca's Paper-environment asset catalog for stable identity."""
        try:
            response = httpx.get(
                f"{self.base_url}/v2/assets/{quote(symbol.strip().upper(), safe='')}",
                headers=self._headers(),
                timeout=15,
            )
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict) or not data.get("id") or not data.get("symbol"):
                raise AlpacaClientError("Alpaca asset response is missing its provider ID or symbol")
            if str(data["symbol"]).upper() != symbol.strip().upper():
                raise AlpacaClientError("Alpaca asset response symbol does not match the request")
            return data
        except AlpacaClientError:
            raise
        except Exception as exc:
            raise self._request_error("asset lookup", exc) from exc

    def get_positions(self) -> list[dict[str, Any]]:
        try:
            response = httpx.get(f"{self.base_url}/v2/positions", headers=self._headers(), timeout=15)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, list):
                raise AlpacaClientError("Alpaca positions response has an invalid format")
            return data
        except AlpacaClientError:
            raise
        except Exception as exc:
            raise self._request_error("positions request", exc) from exc

    def submit_order(self, symbol: str, side: str, qty: int, order_type: str = "market", time_in_force: str = "day") -> dict[str, Any]:
        payload = {
            "symbol": symbol,
            "side": side,
            "qty": qty,
            "type": order_type,
            "time_in_force": time_in_force,
            "order_class": "simple",
        }
        try:
            response = httpx.post(
                f"{self.base_url}/v2/orders", json=payload, headers=self._headers(), timeout=20
            )
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict) or not data.get("id") or not data.get("status"):
                raise AlpacaClientError("Alpaca order response is missing its id or status")
            return data
        except AlpacaClientError:
            raise
        except (
            httpx.ReadTimeout,
            httpx.ReadError,
            httpx.WriteTimeout,
            httpx.WriteError,
            httpx.RemoteProtocolError,
        ) as exc:
            raise AlpacaSubmissionUnknown(
                "Alpaca order response was lost; submission outcome is unknown and reconciliation is required"
            ) from exc
        except Exception as exc:
            raise self._request_error("order submission", exc) from exc

    def get_market_data(self, symbol: str, limit: int = 30, timeframe: str = "1Day") -> list[dict[str, Any]]:
        try:
            self._require_credentials()
            from alpaca.data.historical import StockHistoricalDataClient

            client = StockHistoricalDataClient(self.api_key, self.secret_key)
            response = client.get_stock_bars(
                symbol_or_symbols=symbol,
                limit=limit,
                timeframe=timeframe,
            )
            if not response or symbol not in response:
                raise AlpacaClientError(f"Alpaca returned no market bars for {symbol}")
            bars = response[symbol]
            if not bars:
                raise AlpacaClientError(f"Alpaca returned no market bars for {symbol}")
            return [
                {
                    "symbol": symbol,
                    "timestamp": bar.t.isoformat(),
                    "open": float(bar.o),
                    "high": float(bar.h),
                    "low": float(bar.l),
                    "close": float(bar.c),
                    "volume": int(bar.v),
                }
                for bar in bars
            ]
        except AlpacaClientError:
            raise
        except Exception as exc:
            raise self._request_error("market data request", exc) from exc

    def get_market_data_via_rest(self, symbol: str, limit: int = 30, timeframe: str = "1Day") -> list[dict[str, Any]]:
        try:
            response = httpx.get(
                f"{self.base_url}/v2/stocks/{symbol}/bars",
                params={"limit": limit, "timeframe": timeframe, "adjustment": "raw"},
                headers=self._headers(),
                timeout=15,
            )
            response.raise_for_status()
            payload = response.json()
            items = payload.get("bars") if isinstance(payload, dict) else None
            if not isinstance(items, list) or not items:
                raise AlpacaClientError(f"Alpaca returned no market bars for {symbol}")
            return [
                {
                    "symbol": symbol,
                    "timestamp": item["t"],
                    "open": float(item["o"]),
                    "high": float(item["h"]),
                    "low": float(item["l"]),
                    "close": float(item["c"]),
                    "volume": int(item["v"]),
                }
                for item in items
            ]
        except AlpacaClientError:
            raise
        except Exception as exc:
            raise self._request_error("market data request", exc) from exc

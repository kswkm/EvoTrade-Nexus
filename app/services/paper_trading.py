from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any

from app.schemas.trading import AccountSnapshot, Signal
from app.services.alpaca_client import AlpacaClient, AlpacaClientError, AlpacaSubmissionUnknown
from app.services.risk_engine import RiskEngine
from app.services.trade_executor import TradeExecutor

ORDER_STATUSES = {
    "pending_new": "SUBMITTED",
    "new": "ACCEPTED",
    "accepted": "ACCEPTED",
    "partially_filled": "PARTIALLY_FILLED",
    "filled": "FILLED",
    "canceled": "CANCELED",
    "rejected": "REJECTED",
}


class PaperTradingService:
    def __init__(self, risk_engine: RiskEngine | None = None) -> None:
        self.client = AlpacaClient()
        self.risk_engine = risk_engine or RiskEngine()
        self.executor = TradeExecutor(self.risk_engine)

    def get_account_snapshot(self) -> AccountSnapshot:
        account = self.client.get_account()
        try:
            cash = float(account["cash"])
            equity = float(account["equity"])
            if not math.isfinite(cash) or not math.isfinite(equity) or cash < 0 or equity <= 0:
                raise ValueError("invalid account balances")
            positions = self.client.get_positions()
            current_positions: dict[str, float] = {}
            current_quantities: dict[str, int] = {}
            for entry in positions:
                symbol = str(entry["symbol"])
                market_value = float(entry["market_value"])
                quantity = float(entry["qty"])
                if not math.isfinite(market_value) or market_value < 0 or not math.isfinite(quantity) or quantity < 0:
                    raise ValueError(f"invalid position data for {symbol}")
                current_positions[symbol] = market_value
                current_quantities[symbol] = int(quantity)
        except (KeyError, TypeError, ValueError) as exc:
            raise AlpacaClientError(f"Alpaca account or position data is incomplete: {exc}") from exc
        return AccountSnapshot(
            cash=cash,
            equity=equity,
            emergency_stop=bool(account.get("trading_blocked", False) or account.get("account_blocked", False)),
            daily_loss_pct=0.0,
            current_positions=current_positions,
            current_quantities=current_quantities,
            data_verified=True,
        )

    def submit_order_from_signal(self, signal: Signal, quantity: int, price: float, strategy_version: str = "v1") -> dict[str, object]:
        try:
            snapshot = self.get_account_snapshot()
            bars = self.client.get_market_data(signal.symbol, limit=1, timeframe="1Day")
            latest = bars[-1]
            market_price = float(latest["close"])
            prices = [float(latest[key]) for key in ("open", "high", "low", "close")]
            if str(latest["symbol"]).upper() != signal.symbol.upper() or not all(math.isfinite(value) and value > 0 for value in prices):
                raise ValueError("Alpaca market bar is invalid")
            if prices[1] < prices[2] or prices[1] < max(prices[0], prices[3]) or prices[2] > min(prices[0], prices[3]):
                raise ValueError("Alpaca market bar has inconsistent OHLC values")
            timestamp = datetime.fromisoformat(str(latest["timestamp"]).replace("Z", "+00:00"))
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)
            age_seconds = (datetime.now(timezone.utc) - timestamp.astimezone(timezone.utc)).total_seconds()
            if market_price <= 0 or age_seconds < -300 or age_seconds > 36 * 60 * 60:
                raise ValueError("Alpaca market price is invalid or stale")
            snapshot.market_data_verified = True
        except (AlpacaClientError, KeyError, TypeError, ValueError, IndexError) as exc:
            return {"status": "VALIDATION_FAILED", "accepted": False, "symbol": signal.symbol, "error": str(exc)}

        decision = self.executor.evaluate_signal(signal, quantity, market_price, snapshot)
        if not decision.allowed:
            return {
                "status": "RISK_REJECTED",
                "accepted": False,
                "symbol": signal.symbol,
                "market_price": market_price,
                "reasons": decision.reasons,
                "projected_post_trade_equity": decision.projected_post_trade_equity,
            }

        try:
            response: dict[str, Any] = self.client.submit_order(
                symbol=signal.symbol,
                side=signal.direction,
                qty=quantity,
            )
        except AlpacaSubmissionUnknown as exc:
            return {
                "status": "SUBMISSION_UNKNOWN",
                "accepted": False,
                "symbol": signal.symbol,
                "error": str(exc),
                "reconciliation_status": "RECONCILIATION_REQUIRED",
                "automatic_retry": False,
            }
        except AlpacaClientError as exc:
            return {"status": "SUBMISSION_FAILED", "accepted": False, "symbol": signal.symbol, "error": str(exc)}
        broker_status = ORDER_STATUSES.get(str(response.get("status", "")).lower())
        if broker_status is None:
            return {
                "status": "SUBMISSION_FAILED",
                "accepted": False,
                "symbol": signal.symbol,
                "error": "Unrecognized Alpaca order status",
                "alpaca_response": response,
            }
        return {
            "status": broker_status,
            "accepted": broker_status in {"SUBMITTED", "ACCEPTED", "PARTIALLY_FILLED", "FILLED"},
            "symbol": signal.symbol,
            "market_price": market_price,
            "alpaca_response": response,
            "projected_post_trade_equity": decision.projected_post_trade_equity,
        }

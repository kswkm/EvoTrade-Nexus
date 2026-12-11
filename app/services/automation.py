from __future__ import annotations

from datetime import datetime, timezone

from app.services.alpaca_client import AlpacaClient
from app.services.backtester import Backtester
from app.services.experiment_manager import ExperimentManager
from app.services.market_data_service import MarketDataService
from app.services.market_repository import register_provider_asset, save_market_bars
from app.services.persistence import persist_experiment_result, persist_strategy_version, persist_trade_record
from app.services.strategy_gate import StrategyGate
from app.services.walkforward import WalkforwardValidator


class AutomationService:
    def __init__(self) -> None:
        self.client = AlpacaClient()

    def run_cycle(self, symbol: str, closes: list[float] | None = None, strategy_name: str = "moving_average_crossover") -> dict:
        data_source = "provided_test_or_manual_input"
        collected_at = None
        raw_bars = None
        asset = None
        if closes is None:
            asset_info = self.client.get_asset(symbol)
            asset = register_provider_asset(
                provider="alpaca",
                provider_asset_id=str(asset_info["id"]),
                symbol=str(asset_info["symbol"]),
                name=asset_info.get("name"),
                exchange=asset_info.get("exchange"),
                active=str(asset_info.get("status", "")).lower() == "active",
                source="alpaca_paper_asset_catalog",
            )
            raw = self.client.get_market_data(symbol, limit=30)
            raw_bars = raw
            data_source = "alpaca_paper"
            collected_at = datetime.now(timezone.utc).isoformat()
            normalized = MarketDataService.normalize_bars(raw)
            closes = [bar.close for bar in normalized]

        if len(closes) < 8:
            return {"status": "skipped", "reason": "insufficient closes for automation cycle"}

        backtest = Backtester(initial_cash=100000.0).run(symbol, closes, strategy_name=strategy_name)
        walkforward = WalkforwardValidator(initial_cash=100000.0).validate(symbol, closes, train_window=5, test_window=3)
        gate = StrategyGate()
        approval = gate.evaluate(strategy_name, symbol, closes, train_window=5, test_window=3)

        if raw_bars is not None:
            save_market_bars(
                asset_id=asset.asset_id,
                bars=MarketDataService.normalize_bars(raw_bars),
                timeframe="1Day",
                feed="alpaca_default",
                adjustment_type="alpaca_default",
                provider="alpaca",
                source="alpaca_paper",
                collected_at=datetime.fromisoformat(collected_at),
            )

        persist_strategy_version(
            strategy_name,
            "v1",
            "automated evaluation cycle",
            backtest_return=backtest.total_return,
            walkforward_return=walkforward.average_test_return,
            approved=approval.approved,
        )

        if backtest.trades:
            for trade in backtest.trades[:1]:
                persist_trade_record(symbol, trade.action, trade.quantity, trade.price, "v1", notes=trade.signal)

        experiment = ExperimentManager().run_experiment(
            strategy_name,
            "automated validation cycle",
            approval.backtest_return,
            approval.walkforward_average_return,
        )
        persist_experiment_result(
            strategy_name,
            "automated validation cycle",
            approval.backtest_return,
            approval.walkforward_average_return,
            experiment.winner,
            experiment.status,
        )

        return {
            "status": "ok",
            "symbol": symbol,
            "strategy": strategy_name,
            "approved": approval.approved,
            "backtest_return": round(backtest.total_return, 6),
            "walkforward_average_return": round(walkforward.average_test_return, 6),
            "reasons": approval.reasons,
            "trade_count": backtest.trade_count,
            "data_source": data_source,
            "collected_at": collected_at,
        }

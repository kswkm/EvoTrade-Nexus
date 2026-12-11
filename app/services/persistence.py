from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID
from uuid import uuid4

from app.db.models import ExperimentRecord, StrategyVersionRecord, TradeRecordDB
from app.db.session import SessionLocal
from app.schemas.market import MarketBar


class PersistenceError(RuntimeError):
    """A database write did not complete."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _persist(operation: str, create_record):
    session = None
    try:
        session = SessionLocal()
        record = create_record(session)
        session.commit()
        if record is not None:
            session.refresh(record)
        return record
    except Exception as exc:
        if session is not None:
            session.rollback()
        raise PersistenceError(f"Database {operation} failed: {exc}") from exc
    finally:
        if session is not None:
            session.close()


def persist_market_bars(
    symbol: str,
    bars: list[dict[str, Any]],
    source: str = "alpaca_paper",
    *,
    asset_id: UUID | None = None,
    timeframe: str | None = None,
    feed: str = "alpaca_default",
    adjustment_type: str = "alpaca_default",
    provider: str = "alpaca",
) -> int:
    if asset_id is None or not timeframe:
        raise PersistenceError("Asset-linked market storage requires asset_id and timeframe")
    from app.services.market_repository import save_market_bars

    normalized = [
        MarketBar(
            symbol=str(bar.get("symbol", symbol)),
            timestamp=str(bar["timestamp"]),
            open=float(bar["open"]),
            high=float(bar["high"]),
            low=float(bar["low"]),
            close=float(bar["close"]),
            volume=int(bar["volume"]),
        )
        for bar in bars
    ]
    return save_market_bars(
        asset_id=asset_id,
        bars=normalized,
        timeframe=timeframe,
        feed=feed,
        adjustment_type=adjustment_type,
        provider=provider,
        source=source,
    )


def persist_strategy_version(strategy_name: str, version: str, summary: str, *, backtest_return: float = 0.0, walkforward_return: float = 0.0, approved: bool = False) -> dict:
    record = _persist("strategy version write", lambda session: _add(session, StrategyVersionRecord(
        strategy_name=strategy_name, version=version, summary=summary,
        status="approved" if approved else "candidate", approved=approved,
        backtest_return=backtest_return, walkforward_return=walkforward_return, created_at=_now(),
    )))
    return {"id": record.id, "strategy_name": record.strategy_name, "version": record.version, "status": record.status, "approved": record.approved}


def persist_trade_record(symbol: str, side: str, quantity: int, price: float, strategy_version: str, notes: str = "") -> dict:
    record = _persist("trade record write", lambda session: _add(session, TradeRecordDB(
        symbol=symbol, side=side, quantity=quantity, price=price,
        strategy_version=strategy_version, notes=notes, timestamp=_now(),
    )))
    return {"id": record.id, "symbol": record.symbol, "side": record.side, "quantity": record.quantity, "price": record.price, "strategy_version": record.strategy_version}


def persist_experiment_result(strategy_name: str, hypothesis: str, baseline_return: float, candidate_return: float, winner: str, status: str) -> dict:
    record = _persist("experiment write", lambda session: _add(session, ExperimentRecord(
        experiment_id=f"exp-{uuid4().hex}", strategy_name=strategy_name, hypothesis=hypothesis,
        baseline_return=baseline_return, candidate_return=candidate_return, winner=winner, status=status,
    )))
    return {"experiment_id": record.experiment_id, "strategy_name": record.strategy_name, "winner": record.winner, "status": record.status}


def _add(session, record):
    session.add(record)
    return record

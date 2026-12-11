from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.db.models import AssetIdentifierRecord, AssetRecord, AssetTickerHistoryRecord, MarketBarRecord
from app.db.session import SessionLocal
from app.schemas.market import MarketBar
from app.services.persistence import PersistenceError


class AssetIdentityConflict(ValueError):
    """Provider identity data is missing, conflicting, or ambiguous."""


class MarketDataIntegrityError(ValueError):
    """A market bar or revision does not satisfy the data contract."""


@dataclass(frozen=True)
class ResolvedAsset:
    asset_id: UUID
    provider: str
    provider_asset_id: str
    symbol: str
    exchange: str


def _aware_utc(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value.astimezone(timezone.utc)


def _parse_bar_time(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        return _aware_utc(value, "bar_at")
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return _aware_utc(parsed, "bar_at")


def register_provider_asset(
    *,
    provider: str,
    provider_asset_id: str,
    symbol: str,
    name: str | None = None,
    asset_type: str | None = None,
    exchange: str | None = None,
    currency: str | None = None,
    active: bool = True,
    observed_at: datetime | None = None,
    source: str = "provider_asset_catalog",
) -> ResolvedAsset:
    """Register a stable provider identity and preserve observed ticker changes.

    A provider ID is required. Symbol-only records are never merged into an
    existing asset because symbols can be reused or shared across providers.
    """
    provider = provider.strip().lower()
    provider_asset_id = provider_asset_id.strip()
    symbol = symbol.strip().upper()
    exchange = (exchange or "").strip().upper()
    source = source.strip()
    observed = _aware_utc(observed_at or datetime.now(timezone.utc), "observed_at")
    if not provider or not provider_asset_id or not symbol or not source:
        raise AssetIdentityConflict("provider, provider_asset_id, symbol, and source are required")
    if asset_type is not None and asset_type not in {"STOCK", "ETF", "REIT"}:
        raise AssetIdentityConflict("asset_type must be STOCK, ETF, REIT, or unknown")
    if currency is not None:
        currency = currency.upper()
        if len(currency) != 3:
            raise AssetIdentityConflict("currency must be a three-letter code")

    session = None
    try:
        session = SessionLocal()
        identifier = session.scalar(
            select(AssetIdentifierRecord)
            .where(
                AssetIdentifierRecord.provider == provider,
                AssetIdentifierRecord.provider_asset_id == provider_asset_id,
            )
            .with_for_update()
        )
        current_ticker = session.scalar(
            select(AssetTickerHistoryRecord)
            .where(
                AssetTickerHistoryRecord.provider == provider,
                AssetTickerHistoryRecord.exchange == exchange,
                AssetTickerHistoryRecord.symbol == symbol,
                AssetTickerHistoryRecord.valid_to.is_(None),
            )
            .with_for_update()
        )

        if identifier is not None:
            if current_ticker is not None and current_ticker.asset_identifier_id != identifier.id:
                raise AssetIdentityConflict("provider ticker is already assigned to a different provider asset ID")
            asset = session.get(AssetRecord, identifier.asset_id)
            if asset is None:
                raise AssetIdentityConflict("provider identity references a missing internal asset")
            prior_ticker = session.scalar(
                select(AssetTickerHistoryRecord)
                .where(AssetTickerHistoryRecord.asset_identifier_id == identifier.id, AssetTickerHistoryRecord.valid_to.is_(None))
                .with_for_update()
            )
            if prior_ticker is None:
                raise AssetIdentityConflict("provider identity has no current ticker mapping")
            if (prior_ticker.symbol, prior_ticker.exchange) != (symbol, exchange):
                if observed <= prior_ticker.valid_from:
                    raise AssetIdentityConflict("ticker change observation must be later than the current mapping start")
                prior_ticker.valid_to = observed
                session.add(AssetTickerHistoryRecord(
                    asset_identifier_id=identifier.id,
                    provider=provider,
                    symbol=symbol,
                    exchange=exchange,
                    valid_from=observed,
                    valid_to=None,
                    recorded_at=observed,
                ))
            asset.name = name or asset.name
            asset.asset_type = asset_type or asset.asset_type
            asset.exchange = exchange or asset.exchange
            asset.currency = currency or asset.currency
            asset.active = active
            asset.last_updated_at = observed
        else:
            if current_ticker is not None:
                if observed <= current_ticker.valid_from:
                    raise AssetIdentityConflict("new provider identity observation must be later than current ticker mapping")
                # A different authoritative provider ID means a distinct asset;
                # close the old ticker interval rather than merging identities.
                current_ticker.valid_to = observed

            asset = AssetRecord(
                name=name,
                asset_type=asset_type,
                exchange=exchange or None,
                currency=currency,
                active=active,
                first_seen_at=observed,
                last_updated_at=observed,
            )
            session.add(asset)
            session.flush()
            identifier = AssetIdentifierRecord(
                asset_id=asset.id,
                provider=provider,
                provider_asset_id=provider_asset_id,
                recorded_at=observed,
                source=source,
            )
            session.add(identifier)
            session.flush()
            session.add(AssetTickerHistoryRecord(
                asset_identifier_id=identifier.id,
                provider=provider,
                symbol=symbol,
                exchange=exchange,
                valid_from=observed,
                valid_to=None,
                recorded_at=observed,
            ))

        session.commit()
        return ResolvedAsset(asset.id, provider, provider_asset_id, symbol, exchange)
    except AssetIdentityConflict:
        if session is not None:
            session.rollback()
        raise
    except IntegrityError as exc:
        if session is not None:
            session.rollback()
        raise AssetIdentityConflict(f"provider asset identity conflicts with an existing mapping: {exc.orig}") from exc
    except Exception as exc:
        if session is not None:
            session.rollback()
        raise PersistenceError(f"Database asset registration failed: {exc}") from exc
    finally:
        if session is not None:
            session.close()


def _bar_value(bar: MarketBar | dict[str, Any], key: str) -> Any:
    return getattr(bar, key) if isinstance(bar, MarketBar) else bar[key]


def validate_revision_successor(previous: MarketBarRecord | None, candidate: MarketBarRecord) -> None:
    if previous is None:
        if candidate.revision != 1 or candidate.supersedes_id is not None:
            raise MarketDataIntegrityError("first market bar revision must be revision 1 with no supersedes_id")
        return
    key_fields = ("asset_id", "timeframe", "feed", "adjustment_type", "bar_at")
    if any(getattr(previous, field) != getattr(candidate, field) for field in key_fields):
        raise MarketDataIntegrityError("supersedes_id points to a different market bar key")
    if candidate.supersedes_id != previous.id:
        raise MarketDataIntegrityError("revision must supersede the latest revision for its market bar key")
    if candidate.revision != previous.revision + 1:
        raise MarketDataIntegrityError("revision must increment the prior revision by exactly one")


def save_market_bars(
    *,
    asset_id: UUID,
    bars: list[MarketBar | dict[str, Any]],
    timeframe: str,
    feed: str = "alpaca_default",
    adjustment_type: str = "alpaca_default",
    provider: str = "alpaca",
    source: str = "alpaca_paper",
    collected_at: datetime | None = None,
) -> int:
    """Persist immutable bars, creating a superseding row only for revisions.

    available_at is the system collection time. No upstream correction time is
    inferred because Alpaca does not supply one in this response path.
    """
    if not bars:
        return 0
    timeframe = timeframe.strip()
    feed = feed.strip()
    adjustment_type = adjustment_type.strip()
    provider = provider.strip().lower()
    collected = _aware_utc(collected_at or datetime.now(timezone.utc), "collected_at")
    available = collected
    if not timeframe or not feed or not adjustment_type or not provider or not source:
        raise MarketDataIntegrityError("timeframe, feed, adjustment_type, provider, and source are required")

    session = None
    created = 0
    try:
        session = SessionLocal()
        if session.get(AssetRecord, asset_id) is None:
            raise AssetIdentityConflict(f"unknown asset_id: {asset_id}")

        for bar in bars:
            symbol = str(_bar_value(bar, "symbol")).strip().upper()
            bar_at = _parse_bar_time(_bar_value(bar, "timestamp"))
            values = {key: Decimal(str(_bar_value(bar, key))) for key in ("open", "high", "low", "close")}
            volume = int(_bar_value(bar, "volume"))
            if not symbol or any(not value.is_finite() or value <= 0 for value in values.values()):
                raise MarketDataIntegrityError("market bar symbol and OHLC values must be valid and positive")
            if values["high"] < max(values["open"], values["close"]) or values["low"] > min(values["open"], values["close"]) or values["high"] < values["low"]:
                raise MarketDataIntegrityError("market bar OHLC values are inconsistent")
            if volume < 0:
                raise MarketDataIntegrityError("market bar volume cannot be negative")

            mapped = session.scalar(
                select(AssetIdentifierRecord.id)
                .join(AssetTickerHistoryRecord, AssetTickerHistoryRecord.asset_identifier_id == AssetIdentifierRecord.id)
                .where(
                    AssetIdentifierRecord.asset_id == asset_id,
                    AssetIdentifierRecord.provider == provider,
                    AssetTickerHistoryRecord.provider == provider,
                    AssetTickerHistoryRecord.symbol == symbol,
                    AssetTickerHistoryRecord.valid_to.is_(None),
                )
            )
            if mapped is None:
                raise AssetIdentityConflict(f"symbol {symbol} has no current {provider} mapping to asset {asset_id}")

            key = (
                MarketBarRecord.asset_id == asset_id,
                MarketBarRecord.timeframe == timeframe,
                MarketBarRecord.feed == feed,
                MarketBarRecord.adjustment_type == adjustment_type,
                MarketBarRecord.bar_at == bar_at,
            )
            previous = session.scalar(
                select(MarketBarRecord).where(*key).order_by(MarketBarRecord.revision.desc()).with_for_update()
            )
            if previous is not None and (
                Decimal(str(previous.open)) == values["open"]
                and Decimal(str(previous.high)) == values["high"]
                and Decimal(str(previous.low)) == values["low"]
                and Decimal(str(previous.close)) == values["close"]
                and previous.volume == volume
            ):
                continue

            candidate = MarketBarRecord(
                symbol=symbol,
                timestamp=bar_at.isoformat(),
                open=values["open"],
                high=values["high"],
                low=values["low"],
                close=values["close"],
                volume=volume,
                source=source,
                asset_id=asset_id,
                timeframe=timeframe,
                bar_at=bar_at,
                feed=feed,
                adjustment_type=adjustment_type,
                revision=1 if previous is None else previous.revision + 1,
                supersedes_id=None if previous is None else previous.id,
                available_at=available,
                collected_at=collected,
            )
            validate_revision_successor(previous, candidate)
            session.add(candidate)
            session.flush()
            created += 1

        session.commit()
        return created
    except (AssetIdentityConflict, MarketDataIntegrityError):
        if session is not None:
            session.rollback()
        raise
    except IntegrityError as exc:
        if session is not None:
            session.rollback()
        raise MarketDataIntegrityError(f"market bar revision conflicts with an existing revision: {exc.orig}") from exc
    except Exception as exc:
        if session is not None:
            session.rollback()
        raise PersistenceError(f"Database market bar write failed: {exc}") from exc
    finally:
        if session is not None:
            session.close()


def get_market_bars(
    *,
    asset_id: UUID,
    data_cutoff_at: datetime,
    timeframe: str,
    feed: str = "alpaca_default",
    adjustment_type: str = "alpaca_default",
    start_at: datetime | None = None,
    end_at: datetime | None = None,
) -> list[MarketBarRecord]:
    """Return the latest revision known by data_cutoff_at for each market bar."""
    cutoff = _aware_utc(data_cutoff_at, "data_cutoff_at")
    clauses = [
        MarketBarRecord.asset_id == asset_id,
        MarketBarRecord.timeframe == timeframe,
        MarketBarRecord.feed == feed,
        MarketBarRecord.adjustment_type == adjustment_type,
        MarketBarRecord.bar_at.is_not(None),
        MarketBarRecord.available_at.is_not(None),
        MarketBarRecord.bar_at <= cutoff,
        MarketBarRecord.available_at <= cutoff,
    ]
    if start_at is not None:
        clauses.append(MarketBarRecord.bar_at >= _aware_utc(start_at, "start_at"))
    if end_at is not None:
        clauses.append(MarketBarRecord.bar_at <= _aware_utc(end_at, "end_at"))

    ranked = (
        select(
            MarketBarRecord.id.label("bar_id"),
            func.row_number().over(
                partition_by=(
                    MarketBarRecord.asset_id,
                    MarketBarRecord.timeframe,
                    MarketBarRecord.feed,
                    MarketBarRecord.adjustment_type,
                    MarketBarRecord.bar_at,
                ),
                order_by=(MarketBarRecord.available_at.desc(), MarketBarRecord.revision.desc(), MarketBarRecord.id.desc()),
            ).label("revision_rank"),
        )
        .where(*clauses)
        .subquery()
    )
    session = None
    try:
        session = SessionLocal()
        return list(
            session.scalars(
                select(MarketBarRecord)
                .join(ranked, ranked.c.bar_id == MarketBarRecord.id)
                .where(ranked.c.revision_rank == 1)
                .order_by(MarketBarRecord.bar_at.asc())
            ).all()
        )
    except Exception as exc:
        raise PersistenceError(f"Database point-in-time market data query failed: {exc}") from exc
    finally:
        if session is not None:
            session.close()

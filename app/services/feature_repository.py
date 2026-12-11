"""Persistence and execution orchestration for price-based feature runs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select

from app.db.models import (
    AssetFeatureRecord,
    AssetRecord,
    FeatureDefinitionRecord,
    FeatureRunInputRecord,
    FeatureRunRecord,
)
from app.db.session import SessionLocal
from app.services.feature_engineering import CODE_VERSION, FEATURE_VERSIONS, TRADING_CALENDAR_VERSION, calculate_price_features
from app.services.market_repository import get_market_bars
from app.services.persistence import PersistenceError


class FeatureDefinitionError(RuntimeError):
    """The requested feature definition version is not registered."""


def run_price_feature_calculations(
    *,
    asset_id: UUID,
    data_cutoff_at: datetime,
    timeframe: str = "1Day",
    feed: str = "alpaca_default",
    adjustment_type: str = "alpaca_default",
    code_version: str = CODE_VERSION,
) -> UUID:
    """Calculate and atomically persist one immutable, single-asset feature run."""
    if data_cutoff_at.tzinfo is None or data_cutoff_at.utcoffset() is None:
        raise ValueError("data_cutoff_at must be timezone-aware")
    cutoff = data_cutoff_at.astimezone(timezone.utc)
    if timeframe != "1Day":
        raise ValueError("price features require timeframe='1Day'")

    session = None
    try:
        session = SessionLocal()
        asset = session.get(AssetRecord, asset_id)
        if asset is None:
            raise ValueError(f"unknown asset_id: {asset_id}")
        exchange = asset.exchange or ""
    except ValueError:
        if session is not None:
            session.close()
        raise
    except Exception as exc:
        if session is not None:
            session.close()
        raise PersistenceError(f"Database asset lookup for feature run failed: {exc}") from exc
    else:
        session.close()

    # 550 calendar days covers the 12-month anchor and 253+ daily closes.
    bars = get_market_bars(
        asset_id=asset_id,
        data_cutoff_at=cutoff,
        timeframe=timeframe,
        feed=feed,
        adjustment_type=adjustment_type,
        start_at=cutoff - timedelta(days=550),
    )
    values = calculate_price_features(
        bars,
        asset_id=asset_id,
        data_cutoff_at=cutoff,
        feed=feed,
        adjustment_type=adjustment_type,
        timeframe=timeframe,
        exchange=exchange,
    )

    started_at = datetime.now(timezone.utc)
    completed_at = datetime.now(timezone.utc)
    calculated_count = sum(value.status == "CALCULATED" for value in values)
    run_status = "SUCCEEDED" if calculated_count == len(values) else "PARTIAL" if calculated_count else "FAILED"
    try:
        session = SessionLocal()
        definitions = {
            (item.feature_key, item.version): item
            for item in session.scalars(select(FeatureDefinitionRecord)).all()
        }
        missing = [key for key, version in FEATURE_VERSIONS.items() if (key, version) not in definitions]
        if missing:
            raise FeatureDefinitionError(f"feature definitions are not registered: {', '.join(missing)}")

        run = FeatureRunRecord(
            asset_id=asset_id,
            data_cutoff_at=cutoff,
            timeframe=timeframe,
            feed=feed,
            adjustment_type=adjustment_type,
            code_version=code_version,
            calendar_version=TRADING_CALENDAR_VERSION,
            status=run_status,
            started_at=started_at,
            completed_at=completed_at,
        )
        session.add(run)
        session.flush()
        run_id = run.id

        session.add_all([
            FeatureRunInputRecord(
                feature_run_id=run_id,
                market_bar_id=bar.id,
                revision=bar.revision,
            )
            for bar in bars
        ])
        session.add_all([
            AssetFeatureRecord(
                feature_run_id=run_id,
                feature_definition_id=definitions[(value.feature_key, value.version)].id,
                value=None if value.value is None else Decimal(str(value.value)),
                status=value.status,
                quality=value.quality,
                source=value.source,
                observation_start_at=value.observation_start_at,
                observation_end_at=value.observation_end_at,
                data_cutoff_at=cutoff,
                calculated_at=completed_at,
                reason=value.reason,
            )
            for value in values
        ])
        session.commit()
        return run_id
    except FeatureDefinitionError:
        if session is not None:
            session.rollback()
        raise
    except Exception as exc:
        if session is not None:
            session.rollback()
        raise PersistenceError(f"Database feature run persistence failed: {exc}") from exc
    finally:
        if session is not None:
            session.close()

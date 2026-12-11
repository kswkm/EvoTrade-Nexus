from __future__ import annotations

import os
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db.models import AssetIdentifierRecord, AssetTickerHistoryRecord, MarketBarRecord
from app.services import market_repository as repository
from app.services.market_repository import (
    AssetIdentityConflict,
    MarketDataIntegrityError,
    get_market_bars,
    register_provider_asset,
    save_market_bars,
)
from app.services.persistence import PersistenceError


@pytest.fixture
def postgres_repo(monkeypatch):
    database_url = os.environ.get("EVOTRADE_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set EVOTRADE_TEST_DATABASE_URL to a dedicated migrated PostgreSQL test database")
    engine = create_engine(database_url)
    with engine.connect() as connection:
        revision = connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one_or_none()
    if revision != "0002_assets_market_revisions":
        engine.dispose()
        pytest.fail("PostgreSQL test database must be migrated with alembic upgrade head before repository tests")
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
    monkeypatch.setattr(repository, "SessionLocal", TestSession)
    yield engine, TestSession
    engine.dispose()


def _identity(provider: str = "alpaca", symbol: str | None = None, provider_asset_id: str | None = None, observed_at=None):
    unique = uuid4().hex[:10].upper()
    return register_provider_asset(
        provider=provider,
        provider_asset_id=provider_asset_id or f"asset-{uuid4().hex}",
        symbol=symbol or f"T{unique}",
        exchange="NASDAQ",
        name="Test security",
        observed_at=observed_at or datetime.now(timezone.utc),
        source="test-provider-catalog",
    )


def test_new_asset_and_duplicate_provider_identifier(postgres_repo):
    t0 = datetime(2025, 1, 1, tzinfo=timezone.utc)
    first = _identity(symbol=f"A{uuid4().hex[:8]}", provider_asset_id=f"asset-{uuid4().hex}", observed_at=t0)
    duplicate = register_provider_asset(
        provider=first.provider,
        provider_asset_id=first.provider_asset_id,
        symbol=first.symbol,
        exchange=first.exchange,
        observed_at=datetime(2025, 1, 2, tzinfo=timezone.utc),
        source="test-provider-catalog",
    )
    assert duplicate.asset_id == first.asset_id
    with postgres_repo[1]() as session:
        assert session.scalar(select(func.count()).select_from(AssetIdentifierRecord).where(
            AssetIdentifierRecord.provider_asset_id == first.provider_asset_id
        )) == 1


def test_ticker_change_preserves_previous_identifier_history(postgres_repo):
    provider_id = f"asset-{uuid4().hex}"
    t0 = datetime(2025, 1, 1, tzinfo=timezone.utc)
    t1 = datetime(2025, 3, 1, tzinfo=timezone.utc)
    before = register_provider_asset(
        provider="alpaca", provider_asset_id=provider_id, symbol=f"OLD{uuid4().hex[:5]}",
        exchange="NASDAQ", observed_at=t0, source="test-catalog",
    )
    after = register_provider_asset(
        provider="alpaca", provider_asset_id=provider_id, symbol=f"NEW{uuid4().hex[:5]}",
        exchange="NASDAQ", observed_at=t1, source="test-catalog",
    )
    assert before.asset_id == after.asset_id
    with postgres_repo[1]() as session:
        history = list(session.scalars(select(AssetTickerHistoryRecord).where(
            AssetTickerHistoryRecord.asset_identifier_id == session.scalar(select(AssetIdentifierRecord.id).where(
                AssetIdentifierRecord.provider_asset_id == provider_id
            ))
        ).order_by(AssetTickerHistoryRecord.valid_from)))
    assert len(history) == 2
    assert history[0].valid_to == t1
    assert history[1].valid_to is None


def test_same_ticker_from_different_providers_does_not_merge(postgres_repo):
    symbol = f"X{uuid4().hex[:8]}"
    first = _identity("provider-one", symbol, f"id-one-{uuid4().hex}")
    second = _identity("provider-two", symbol, f"id-two-{uuid4().hex}")
    assert first.asset_id != second.asset_id


def test_revision_chain_is_immutable_and_pit_uses_cutoff(postgres_repo):
    asset = _identity()
    bar_at = datetime(2025, 1, 2, tzinfo=timezone.utc)
    collected1 = datetime(2025, 1, 3, tzinfo=timezone.utc)
    collected2 = datetime(2025, 1, 5, tzinfo=timezone.utc)
    base = {
        "symbol": asset.symbol,
        "timestamp": bar_at.isoformat(),
        "open": 100.0,
        "high": 102.0,
        "low": 99.0,
        "close": 101.0,
        "volume": 1000,
    }
    assert save_market_bars(asset_id=asset.asset_id, bars=[base], timeframe="1Day", collected_at=collected1) == 1
    assert save_market_bars(asset_id=asset.asset_id, bars=[base], timeframe="1Day", collected_at=collected2) == 0
    revised = {**base, "close": 101.5}
    assert save_market_bars(asset_id=asset.asset_id, bars=[revised], timeframe="1Day", collected_at=collected2) == 1

    before_revision = get_market_bars(
        asset_id=asset.asset_id,
        data_cutoff_at=datetime(2025, 1, 4, tzinfo=timezone.utc),
        timeframe="1Day",
    )
    after_revision = get_market_bars(
        asset_id=asset.asset_id,
        data_cutoff_at=datetime(2025, 1, 6, tzinfo=timezone.utc),
        timeframe="1Day",
    )
    assert len(before_revision) == len(after_revision) == 1
    assert before_revision[0].revision == 1
    assert float(before_revision[0].close) == 101.0
    assert after_revision[0].revision == 2
    assert float(after_revision[0].close) == 101.5
    assert after_revision[0].supersedes_id == before_revision[0].id


def test_revision_relation_and_duplicate_revision_are_database_enforced(postgres_repo):
    asset = _identity()
    bar_at = datetime(2025, 2, 2, tzinfo=timezone.utc)
    saved = {"symbol": asset.symbol, "timestamp": bar_at.isoformat(), "open": 10, "high": 11, "low": 9, "close": 10, "volume": 50}
    save_market_bars(asset_id=asset.asset_id, bars=[saved], timeframe="1Day")
    with postgres_repo[1]() as session:
        first = session.scalar(select(MarketBarRecord).where(MarketBarRecord.asset_id == asset.asset_id))
        duplicate = MarketBarRecord(
            symbol=first.symbol, timestamp=first.timestamp, open=first.open, high=first.high,
            low=first.low, close=first.close, volume=first.volume, source=first.source,
            asset_id=first.asset_id, timeframe=first.timeframe, bar_at=first.bar_at,
            feed=first.feed, adjustment_type=first.adjustment_type, revision=1,
            available_at=datetime.now(timezone.utc), collected_at=datetime.now(timezone.utc),
        )
        session.add(duplicate)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        invalid_successor = MarketBarRecord(
            symbol=first.symbol, timestamp=first.timestamp, open=first.open, high=first.high,
            low=first.low, close=first.close, volume=first.volume, source=first.source,
            asset_id=first.asset_id, timeframe=first.timeframe, bar_at=first.bar_at,
            feed=first.feed, adjustment_type=first.adjustment_type, revision=first.revision + 2,
            supersedes_id=first.id, available_at=datetime.now(timezone.utc), collected_at=datetime.now(timezone.utc),
        )
        session.add(invalid_successor)
        with pytest.raises(DBAPIError):
            session.commit()
        session.rollback()


def test_market_write_refuses_unmapped_assets(postgres_repo):
    with pytest.raises(AssetIdentityConflict):
        save_market_bars(
            asset_id=uuid4(),
            bars=[{"symbol": "UNKNOWN", "timestamp": "2025-01-01T00:00:00+00:00", "open": 1, "high": 1, "low": 1, "close": 1, "volume": 0}],
            timeframe="1Day",
        )


def test_database_failure_is_fail_closed(monkeypatch):
    def unavailable():
        raise RuntimeError("test database unavailable")

    monkeypatch.setattr(repository, "SessionLocal", unavailable)
    with pytest.raises(PersistenceError):
        register_provider_asset(
            provider="alpaca", provider_asset_id=f"id-{uuid4().hex}", symbol="FAIL",
            observed_at=datetime.now(timezone.utc), source="test",
        )

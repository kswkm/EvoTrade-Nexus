from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app.db.models import AssetFeatureRecord, FeatureDefinitionRecord, FeatureRunInputRecord, FeatureRunRecord
from app.services import feature_repository, market_repository
from app.services.feature_engineering import _sessions_between
from app.services.feature_repository import run_price_feature_calculations
from app.services.market_repository import register_provider_asset, save_market_bars


@pytest.fixture
def postgres_feature_db(monkeypatch):
    database_url = os.environ.get("EVOTRADE_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set EVOTRADE_TEST_DATABASE_URL to a dedicated migrated PostgreSQL test database")
    engine = create_engine(database_url)
    with engine.connect() as connection:
        revision = connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one_or_none()
    if revision != "0004_fundamental_data":
        engine.dispose()
        pytest.fail("PostgreSQL test database must be migrated with alembic upgrade head before feature tests")
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
    monkeypatch.setattr(market_repository, "SessionLocal", TestSession)
    monkeypatch.setattr(feature_repository, "SessionLocal", TestSession)
    yield engine, TestSession
    engine.dispose()


def test_feature_run_records_pit_inputs_revisions_and_reproducible_results(postgres_feature_db):
    engine, TestSession = postgres_feature_db
    unique = uuid4().hex[:10].upper()
    last_day = date(2025, 3, 31)
    sessions = _sessions_between(date(2023, 1, 1), last_day)[-280:]
    asset = register_provider_asset(
        provider="alpaca", provider_asset_id=f"feature-{uuid4().hex}", symbol=f"F{unique}",
        exchange="NASDAQ", observed_at=datetime(2023, 1, 1, tzinfo=timezone.utc), source="test-catalog",
    )
    cutoff_before = datetime.combine(sessions[-1], datetime.min.time(), timezone.utc) + timedelta(days=2)
    collected_before = cutoff_before - timedelta(hours=1)
    bars = []
    for index, day in enumerate(sessions):
        bars.append({
            "symbol": asset.symbol,
            "timestamp": datetime.combine(day, datetime.min.time(), timezone.utc).isoformat(),
            "open": 50.0 + index,
            "high": 52.0 + index,
            "low": 49.0 + index,
            "close": 51.0 + index,
            "volume": 1000 + index,
        })
    assert save_market_bars(asset_id=asset.asset_id, bars=bars, timeframe="1Day", collected_at=collected_before) == len(bars)

    first_run = run_price_feature_calculations(asset_id=asset.asset_id, data_cutoff_at=cutoff_before)
    # Re-running the same definition and PIT inputs produces a separate auditable run with equal values.
    repeated_run = run_price_feature_calculations(asset_id=asset.asset_id, data_cutoff_at=cutoff_before)

    revised_bar = {**bars[-10], "close": bars[-10]["close"] + 0.5}
    collected_after = cutoff_before + timedelta(hours=1)
    assert save_market_bars(asset_id=asset.asset_id, bars=[revised_bar], timeframe="1Day", collected_at=collected_after) == 1
    second_cutoff = collected_after + timedelta(days=1)
    second_run = run_price_feature_calculations(asset_id=asset.asset_id, data_cutoff_at=second_cutoff)

    with TestSession() as session:
        run1 = session.get(FeatureRunRecord, first_run)
        run2 = session.get(FeatureRunRecord, repeated_run)
        run3 = session.get(FeatureRunRecord, second_run)
        assert run1.status == run2.status == run3.status == "SUCCEEDED"
        inputs1 = list(session.scalars(select(FeatureRunInputRecord).where(FeatureRunInputRecord.feature_run_id == first_run)))
        inputs3 = list(session.scalars(select(FeatureRunInputRecord).where(FeatureRunInputRecord.feature_run_id == second_run)))
        assert len(inputs1) == len(inputs3) == len(bars)
        # Locate the intended revision by its bar timestamp; all other input IDs stay immutable.
        revised_at = datetime.fromisoformat(bars[-10]["timestamp"])
        from app.db.models import MarketBarRecord
        old_record = session.scalar(select(MarketBarRecord).where(MarketBarRecord.asset_id == asset.asset_id, MarketBarRecord.bar_at == revised_at, MarketBarRecord.revision == 1))
        new_record = session.scalar(select(MarketBarRecord).where(MarketBarRecord.asset_id == asset.asset_id, MarketBarRecord.bar_at == revised_at, MarketBarRecord.revision == 2))
        assert old_record is not None and new_record is not None
        manifest1 = {item.market_bar_id: item.revision for item in inputs1}
        manifest3 = {item.market_bar_id: item.revision for item in inputs3}
        assert manifest1[old_record.id] == 1
        assert new_record.id not in manifest1
        assert manifest3[new_record.id] == 2
        session.add(FeatureRunInputRecord(feature_run_id=first_run, market_bar_id=new_record.id, revision=2))
        with pytest.raises(DBAPIError):
            session.commit()
        session.rollback()

        values1 = list(session.scalars(select(AssetFeatureRecord).where(AssetFeatureRecord.feature_run_id == first_run).order_by(AssetFeatureRecord.feature_definition_id)))
        values2 = list(session.scalars(select(AssetFeatureRecord).where(AssetFeatureRecord.feature_run_id == repeated_run).order_by(AssetFeatureRecord.feature_definition_id)))
        assert [(row.feature_definition_id, row.value, row.status) for row in values1] == [
            (row.feature_definition_id, row.value, row.status) for row in values2
        ]
        assert len(values1) == 5

        definition = session.scalar(select(FeatureDefinitionRecord).where(FeatureDefinitionRecord.feature_key == "momentum_3m", FeatureDefinitionRecord.version == 1))
        old_value = next(row.value for row in values1 if row.feature_definition_id == definition.id)
        next_version = session.scalar(select(func.max(FeatureDefinitionRecord.version)).where(FeatureDefinitionRecord.feature_key == "momentum_3m")) + 1
        session.add(FeatureDefinitionRecord(
            feature_key="momentum_3m", version=next_version, formula="new approved formula version",
            lookback={"calendar_months": 3, "anchor": "on_or_before"}, unit="fraction",
            annualization_factor=None, created_at=datetime.now(timezone.utc),
        ))
        session.commit()
        session.refresh(values1[0])
        assert next(row.value for row in values1 if row.feature_definition_id == definition.id) == old_value
        with pytest.raises(DBAPIError):
            session.execute(update(AssetFeatureRecord).where(AssetFeatureRecord.id == values1[0].id).values(reason="tampered"))
        session.rollback()

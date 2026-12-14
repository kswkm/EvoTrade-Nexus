from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, select, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db.models import (
    AssetRecord,
    FeatureRunFundamentalInputRecord,
    FeatureRunRecord,
    FundamentalEntityAssetRecord,
    FundamentalEntityRecord,
    FundamentalObservationRecord,
)
from app.services import fundamental_repository as repository
from app.services.fundamental_repository import (
    FundamentalIntegrityError,
    link_fundamental_entity_to_asset,
    record_feature_run_fundamental_inputs,
    record_fundamental_collection_run,
    register_fundamental_entity,
    save_fundamental_observation,
)


@pytest.fixture
def postgres_fundamental_db(monkeypatch):
    database_url = os.environ.get("EVOTRADE_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set EVOTRADE_TEST_DATABASE_URL to a dedicated PostgreSQL 16 database migrated to head")
    engine = create_engine(database_url)
    with engine.connect() as connection:
        revision = connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one_or_none()
        server_version = connection.exec_driver_sql("SHOW server_version_num").scalar_one()
    if revision != "0006_collect_store":
        engine.dispose()
        pytest.fail("PostgreSQL test database must be migrated with alembic upgrade head before fundamental tests")
    if int(server_version) // 10000 != 16:
        engine.dispose()
        pytest.fail("Fundamental migration and trigger tests require PostgreSQL 16")
    test_session = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
    monkeypatch.setattr(repository, "SessionLocal", test_session)
    yield engine, test_session
    engine.dispose()


def _cik() -> str:
    return str(uuid4().int % 10_000_000_000).zfill(10)


def _entity() -> tuple[UUID, str]:
    cik = _cik()
    entity_id = register_fundamental_entity(provider="sec_edgar", provider_entity_id=cik, entity_type="ISSUER", legal_name="Example Issuer")
    return entity_id, cik


def _asset(test_session, *, at: datetime | None = None):
    observed = at or datetime.now(timezone.utc)
    asset = AssetRecord(
        name="Test security", asset_type="STOCK", exchange="NASDAQ", currency="USD",
        active=True, first_seen_at=observed, last_updated_at=observed,
    )
    with test_session() as session:
        session.add(asset)
        session.commit()
        session.refresh(asset)
        return asset.id


def _observation(entity_id, *, record_id: str | None = None, available_at: datetime | None = None, **overrides) -> int:
    values = {
        "fundamental_entity_id": entity_id,
        "provider": "sec_edgar",
        "source_type": "COMPANY_FACTS",
        "provider_dataset": "companyfacts",
        "provider_record_id": record_id or f"fact-{uuid4()}",
        "metric": "revenue",
        "source_metric": "RevenueFromContractWithCustomerExcludingAssessedTax",
        "taxonomy": "us-gaap",
        "xbrl_concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
        "context_id": None,
        "value_numeric": Decimal("1234.50"),
        "unit": "USD",
        "currency": "USD",
        "fiscal_period_start": date(2025, 1, 1),
        "fiscal_period_end": date(2025, 12, 31),
        "period_type": "DURATION",
        "form_type": "10-K",
        "accession_number": "0000000000-25-000001",
        "filed_at": date(2026, 2, 15),
        "available_at": available_at or datetime.now(timezone.utc),
        "pit_mode": "OBSERVED",
        "timestamp_precision": "DATE",
        "normalization_version": "fundamental-normalizer-v1",
        "quality": "VALID",
    }
    values.update(overrides)
    return save_fundamental_observation(**values)


def _assert_trigger_integrity_error(exc_info, constraint_name: str) -> None:
    cause = exc_info.value.__cause__
    assert isinstance(cause, IntegrityError)
    assert cause.orig.sqlstate == "23514"
    assert cause.orig.diag.constraint_name == constraint_name


def test_cik_registration_is_unique_and_same_entity_can_link_multiple_assets(postgres_fundamental_db):
    _, test_session = postgres_fundamental_db
    entity_id, cik = _entity()
    with pytest.raises(FundamentalIntegrityError):
        register_fundamental_entity(provider="sec_edgar", provider_entity_id=str(int(cik)), entity_type="ISSUER")

    first_asset = _asset(test_session)
    second_asset = _asset(test_session)
    valid_from = datetime(2024, 1, 1, tzinfo=timezone.utc)
    link_fundamental_entity_to_asset(
        fundamental_entity_id=entity_id, asset_id=first_asset, valid_from=valid_from,
        mapping_source="reviewed issuer catalog", mapping_quality="VERIFIED",
    )
    link_fundamental_entity_to_asset(
        fundamental_entity_id=entity_id, asset_id=second_asset, valid_from=valid_from,
        mapping_source="reviewed issuer catalog", mapping_quality="REVIEWED",
    )
    with test_session() as session:
        mappings = list(session.scalars(select(FundamentalEntityAssetRecord).where(
            FundamentalEntityAssetRecord.fundamental_entity_id == entity_id,
        )))
        assert len(mappings) == 2
        assert session.get(FundamentalEntityRecord, entity_id).provider_entity_id == cik


def test_asset_mapping_requires_existing_asset_and_rejects_conflicting_overlap(postgres_fundamental_db):
    _, test_session = postgres_fundamental_db
    entity_a, _ = _entity()
    entity_b, _ = _entity()
    asset_id = _asset(test_session)
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    with pytest.raises(FundamentalIntegrityError, match="unknown asset_id"):
        link_fundamental_entity_to_asset(
            fundamental_entity_id=entity_a, asset_id=uuid4(), valid_from=start,
            mapping_source="test", mapping_quality="VERIFIED",
        )
    link_fundamental_entity_to_asset(
        fundamental_entity_id=entity_a, asset_id=asset_id, valid_from=start,
        mapping_source="reviewed source", mapping_quality="VERIFIED",
    )
    with pytest.raises(FundamentalIntegrityError, match="overlapping or conflicting") as exc_info:
        link_fundamental_entity_to_asset(
            fundamental_entity_id=entity_b, asset_id=asset_id, valid_from=start + timedelta(days=1),
            mapping_source="reviewed source", mapping_quality="VERIFIED",
        )
    _assert_trigger_integrity_error(exc_info, "ck_fundamental_entity_assets_trigger_integrity")


def test_observation_revision_chain_and_context_unit_rows_are_preserved(postgres_fundamental_db):
    _, test_session = postgres_fundamental_db
    entity_id, _ = _entity()
    run_id = uuid4().hex
    first_time = datetime(2026, 2, 16, tzinfo=timezone.utc)
    first_record_id = f"fact-revision-chain-{run_id}"
    first_id = _observation(entity_id, record_id=first_record_id, available_at=first_time)
    second_id = _observation(
        entity_id, record_id=first_record_id, available_at=first_time + timedelta(days=2),
        revision=2, supersedes_id=first_id, value_numeric=Decimal("1250"),
    )
    usd_context_id = _observation(
        entity_id, record_id=f"fact-context-usd-{run_id}", context_id="ctx-consolidated", value_numeric=Decimal("7"),
    )
    share_context_id = _observation(
        entity_id, record_id=f"fact-context-shares-{run_id}", context_id="ctx-class-a",
        value_numeric=Decimal("9"), unit="shares", currency=None,
    )
    with test_session() as session:
        first = session.get(FundamentalObservationRecord, first_id)
        second = session.get(FundamentalObservationRecord, second_id)
        assert second.supersedes_id == first.id and second.revision == first.revision + 1
        assert session.get(FundamentalObservationRecord, usd_context_id).context_id == "ctx-consolidated"
        assert session.get(FundamentalObservationRecord, share_context_id).unit == "shares"
        assert session.get(FundamentalObservationRecord, share_context_id).currency is None


def test_invalid_supersedes_and_duplicate_revision_are_rejected(postgres_fundamental_db):
    _, _test_session = postgres_fundamental_db
    entity_id, _ = _entity()
    other_entity_id, _ = _entity()
    run_id = uuid4().hex
    base_record_id = f"fact-base-{run_id}"
    unrelated_record_id = f"fact-unrelated-{run_id}"
    base_id = _observation(entity_id, record_id=base_record_id)
    unrelated_id = _observation(entity_id, record_id=unrelated_record_id)
    with pytest.raises(FundamentalIntegrityError, match="different fundamental fact identity") as exc_info:
        _observation(entity_id, record_id=base_record_id, revision=2, supersedes_id=unrelated_id)
    _assert_trigger_integrity_error(exc_info, "ck_fundamental_observations_trigger_integrity")
    with pytest.raises(FundamentalIntegrityError, match="different fundamental fact identity") as exc_info:
        _observation(other_entity_id, record_id=base_record_id, revision=2, supersedes_id=base_id)
    _assert_trigger_integrity_error(exc_info, "ck_fundamental_observations_trigger_integrity")
    with pytest.raises(FundamentalIntegrityError):
        _observation(entity_id, record_id=base_record_id)


def test_fundamental_observations_are_append_only(postgres_fundamental_db):
    _, test_session = postgres_fundamental_db
    entity_id, _ = _entity()
    observation_id = _observation(entity_id)
    with test_session() as session:
        with pytest.raises(DBAPIError):
            session.execute(update(FundamentalObservationRecord).where(
                FundamentalObservationRecord.id == observation_id,
            ).values(value_numeric=Decimal("0")))
            session.commit()
        session.rollback()


def test_collection_runs_record_success_failure_and_partial_entity_results(postgres_fundamental_db):
    _, test_session = postgres_fundamental_db
    success_entity, _ = _entity()
    failed_entity, _ = _entity()
    now = datetime.now(timezone.utc)
    run_id = record_fundamental_collection_run(
        provider="sec_edgar", started_at=now - timedelta(seconds=1), completed_at=now,
        status="PARTIAL", collector_version="sec-collector-not-connected-v1",
        items=[
            {"fundamental_entity_id": success_entity, "status": "SUCCEEDED", "observation_count": 1, "attempted_at": now},
            {"fundamental_entity_id": failed_entity, "status": "FAILED", "observation_count": 0, "error_detail": "fixture failure", "attempted_at": now},
        ],
        scope={"kind": "test fixture"},
    )
    observation_id = _observation(success_entity, collection_run_id=run_id)
    with test_session() as session:
        run = session.get(repository.FundamentalCollectionRunRecord, run_id)
        assert run.status == "PARTIAL"
        assert run.collector_version == "sec-collector-not-connected-v1"
        assert session.get(FundamentalObservationRecord, observation_id).collection_run_id == run_id

    successful_run_id = record_fundamental_collection_run(
        provider="sec_edgar", started_at=now, completed_at=now, status="SUCCEEDED",
        collector_version="sec-collector-not-connected-v1", scope={"kind": "test fixture"},
        items=[{"fundamental_entity_id": success_entity, "status": "SUCCEEDED", "observation_count": 0, "attempted_at": now}],
    )
    failed_run_id = record_fundamental_collection_run(
        provider="sec_edgar", started_at=now, completed_at=now, status="FAILED",
        collector_version="sec-collector-not-connected-v1",
        scope={"kind": "test fixture"},
        items=[{"fundamental_entity_id": failed_entity, "status": "FAILED", "observation_count": 0, "attempted_at": now}],
        error_summary="test-only failure record",
    )
    with test_session() as session:
        assert session.get(repository.FundamentalCollectionRunRecord, successful_run_id).status == "SUCCEEDED"
        assert session.get(repository.FundamentalCollectionRunRecord, failed_run_id).status == "FAILED"


def test_feature_fundamental_input_enforces_fk_revision_and_cutoff(postgres_fundamental_db):
    _, test_session = postgres_fundamental_db
    entity_id, _ = _entity()
    asset_id = _asset(test_session)
    now = datetime.now(timezone.utc)
    observation_id = _observation(entity_id, asset_id=asset_id, available_at=now - timedelta(minutes=1))
    run_id = uuid4()
    with test_session() as session:
        session.add(FeatureRunRecord(
            id=run_id, asset_id=asset_id, data_cutoff_at=now, timeframe="1Day",
            feed="alpaca_default", adjustment_type="raw", code_version="test",
            calendar_version="test", status="FAILED", started_at=now, completed_at=now,
        ))
        session.commit()
    assert record_feature_run_fundamental_inputs(
        feature_run_id=run_id, observations=[(observation_id, 1)],
    ) == 1
    with test_session() as session:
        assert session.scalar(select(FeatureRunFundamentalInputRecord.revision).where(
            FeatureRunFundamentalInputRecord.feature_run_id == run_id,
        )) == 1
    with pytest.raises(FundamentalIntegrityError, match="revision") as exc_info:
        record_feature_run_fundamental_inputs(
            feature_run_id=run_id, observations=[(observation_id, 2)],
        )
    _assert_trigger_integrity_error(exc_info, "ck_feature_run_fundamental_inputs_trigger_integrity")
    with pytest.raises(FundamentalIntegrityError):
        record_feature_run_fundamental_inputs(
            feature_run_id=run_id, observations=[(999999999, 1)],
        )


def test_pit_usable_time_requires_approved_policy_and_unavailable_publication_stays_null(postgres_fundamental_db):
    _, _test_session = postgres_fundamental_db
    entity_id, _ = _entity()
    with pytest.raises(FundamentalIntegrityError, match="approved PIT policy"):
        _observation(
            entity_id, pit_mode="HISTORICAL", pit_usable_at=datetime(2026, 2, 16, tzinfo=timezone.utc),
            pit_policy_version="unapproved-policy-v1", availability_basis="assumed",
        )
    observation_id = _observation(entity_id, pit_mode="HISTORICAL")
    with repository.SessionLocal() as session:
        row = session.get(FundamentalObservationRecord, observation_id)
        assert row.published_at is None
        assert row.pit_usable_at is None
        assert row.available_at is not None

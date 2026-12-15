from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.db.models import (
    FundamentalCollectionAttemptEventRecord,
    FundamentalCollectionAttemptRecord,
    FundamentalCollectionRunItemRecord,
    FundamentalCollectionRunPayloadRecord,
    FundamentalCollectionRunRecord,
    FundamentalEntityRecord,
    FundamentalObservationRecord,
    FundamentalPayloadManifestRecord,
    FundamentalPayloadObjectRecord,
)
from app.services import fundamental_repository as repository
from app.services.fundamental_repository import (
    FundamentalIntegrityError,
    FundamentalPersistenceError,
)
from app.services.fundamental_repository import build_logical_fact_id
from app.services.raw_payload_store import LocalRawPayloadStore


@pytest.fixture
def postgres_collection_db(monkeypatch, postgres_test_database):
    engine, factory = postgres_test_database
    monkeypatch.setattr(repository, "SessionLocal", factory)
    return engine, factory


def test_attempt_idempotency_and_append_only_event_sequence(postgres_collection_db):
    engine, factory = postgres_collection_db
    now = datetime.now(timezone.utc)
    scope = {"forms": ["10-K", "10-Q"], "issuer": "synthetic-test"}
    key = f"attempt-{uuid4()}"
    first = repository.start_collection_attempt(provider="sec_edgar", dataset="companyfacts",
        idempotency_key=key, scope=scope, collector_version="test", started_at=now)
    assert repository.start_collection_attempt(provider="sec_edgar", dataset="companyfacts",
        idempotency_key=key, scope=scope, collector_version="test", started_at=now) == first
    with pytest.raises(FundamentalIntegrityError):
        repository.start_collection_attempt(provider="sec_edgar", dataset="companyfacts",
            idempotency_key=key, scope={"different": True}, collector_version="test", started_at=now)
    with factory() as session:
        attempt = session.get(FundamentalCollectionAttemptRecord, first)
        assert attempt.scope_hash
        assert session.scalar(select(func.count()).select_from(FundamentalCollectionAttemptEventRecord).where(
            FundamentalCollectionAttemptEventRecord.attempt_id == first)) == 1
        assert session.scalar(select(FundamentalCollectionAttemptEventRecord.event_type).where(
            FundamentalCollectionAttemptEventRecord.attempt_id == first)) == "STARTED"
    with pytest.raises(FundamentalIntegrityError):
        repository.append_collection_attempt_event(attempt_id=first, event_key="bad-outcome",
            event_type="ENTITY_SUCCEEDED", fundamental_entity_id=uuid4(), attempt_number=1, occurred_at=now)
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(FundamentalCollectionAttemptEventRecord).where(
            FundamentalCollectionAttemptEventRecord.attempt_id == first)) == 1


def test_atomic_entity_result_persists_payload_observation_and_attempt_outcome(
    postgres_collection_db, tmp_path
):
    engine, factory = postgres_collection_db
    now = datetime.now(timezone.utc)
    cik = str(uuid4().int % 10_000_000_000).zfill(10)
    entity_id = repository.register_fundamental_entity(provider="sec_edgar",
        provider_entity_id=cik, entity_type="ISSUER",
        legal_name="Synthetic fixture issuer")
    attempt_id = repository.start_collection_attempt(provider="sec_edgar", dataset="companyfacts",
        idempotency_key=f"atomic-{uuid4()}", scope={"entity": str(entity_id)},
        collector_version="test", started_at=now)
    repository.append_collection_attempt_event(attempt_id=attempt_id, event_key="entity-1-start",
        event_type="ENTITY_STARTED", fundamental_entity_id=entity_id, attempt_number=1, occurred_at=now)

    stored = LocalRawPayloadStore(tmp_path).put(f"synthetic fixture {uuid4()}; no SEC request was made".encode())
    manifest_id = repository.record_payload_manifest(sha256=stored.sha256, payload_uri=stored.uri,
        byte_length=stored.byte_length, provider="sec_edgar", dataset="companyfacts",
        fundamental_entity_id=entity_id, provider_entity_id="synthetic-test",
        original_filename="fixture.json", content_type="application/json",
        request_identifier="/synthetic-fixture", idempotency_key=f"payload-{uuid4()}", retrieved_at=now)
    obs = FundamentalObservationRecord(
        fundamental_entity_id=entity_id, asset_id=None, provider="sec_edgar",
        source_type="COMPANY_FACTS", provider_dataset="companyfacts",
        provider_record_id=f"fixture-{uuid4()}", metric="fixture_metric", source_metric="us-gaap:Fixture",
        taxonomy="us-gaap", xbrl_concept="Fixture", context_id="FY", value_numeric=Decimal("12.5"),
        value_text=None, unit="USD", currency="USD", fiscal_period_start=None,
        fiscal_period_end=None, period_type="UNKNOWN", form_type="10-K", accession_number="0000000000-00-000001",
        filed_at=None, accepted_at=None, published_at=None, available_at=now, pit_usable_at=None,
        pit_mode="OBSERVED", pit_policy_version=None, timestamp_precision="UNKNOWN",
        availability_basis="collector_receipt", revision=1, supersedes_id=None,
        source_payload_uri=stored.uri, payload_hash=stored.sha256, normalization_version="test-v1",
        quality="VALID", quality_reason=None, collection_run_id=None, created_at=now,
    )
    logical_id, identity = build_logical_fact_id(cik=cik, dataset="companyfacts",
        taxonomy="us-gaap", concept="Fixture", unit="USD", currency="USD",
        fiscal_period_start=None, fiscal_period_end=None, context_signature="FY")
    lineage = {obs.provider_record_id: {"logical_fact_id": logical_id, "logical_revision": 1,
        "identity_version": "v1", "identity_payload": identity, "supersedes_observation_id": None}}
    run_id, observation_ids = repository.persist_entity_collection_result(
        attempt_id=attempt_id, provider="sec_edgar", fundamental_entity_id=entity_id,
        started_at=now, completed_at=now, status="SUCCEEDED", collector_version="test",
        observations=[obs], payload_manifest_ids=[manifest_id], logical_lineage=lineage)
    assert len(observation_ids) == 1
    retry_run_id, retry_observation_ids = repository.persist_entity_collection_result(
        attempt_id=attempt_id, provider="sec_edgar", fundamental_entity_id=entity_id,
        started_at=now, completed_at=now, status="SUCCEEDED", collector_version="test",
        observations=[obs], payload_manifest_ids=[manifest_id])
    assert (retry_run_id, retry_observation_ids) == (run_id, observation_ids)
    with factory() as session:
        assert session.get(FundamentalCollectionRunRecord, run_id) is not None
        assert session.scalar(select(func.count()).select_from(FundamentalCollectionRunRecord).where(
            FundamentalCollectionRunRecord.scope["attempt_id"].astext == str(attempt_id))) == 1
        assert session.get(FundamentalObservationRecord, observation_ids[0]).collection_run_id == run_id
        with pytest.raises(DBAPIError):
            with session.begin_nested():
                session.execute(text(
                    "UPDATE fundamental_payload_objects SET byte_length=byte_length WHERE sha256=:digest"),
                    {"digest": stored.sha256})
        events = list(session.scalars(select(FundamentalCollectionAttemptEventRecord).where(
            FundamentalCollectionAttemptEventRecord.attempt_id == attempt_id).order_by(FundamentalCollectionAttemptEventRecord.event_no)))
        assert [event.event_type for event in events] == ["STARTED", "ENTITY_STARTED", "ENTITY_SUCCEEDED"]


def test_payload_manifest_refuses_missing_or_corrupt_file(postgres_collection_db, tmp_path):
    payload = LocalRawPayloadStore(tmp_path).put(b"fixture")
    from pathlib import Path
    from urllib.parse import unquote, urlparse
    path = Path(unquote(urlparse(payload.uri).path.lstrip("/")))
    path.write_bytes(b"corrupt")
    with pytest.raises(FundamentalIntegrityError):
        repository.record_payload_manifest(sha256=payload.sha256, payload_uri=payload.uri,
            byte_length=payload.byte_length, provider="sec_edgar", dataset="companyfacts",
            provider_entity_id="synthetic", original_filename="fixture", request_identifier="/test",
            retrieved_at=datetime.now(timezone.utc))


def test_manifest_idempotency_and_lineage_identity_are_deterministic(postgres_collection_db, tmp_path):
    payload = LocalRawPayloadStore(tmp_path).put(f"payload-{uuid4()}".encode())
    key = f"manifest-{uuid4()}"
    args = dict(sha256=payload.sha256, payload_uri=payload.uri, byte_length=payload.byte_length,
        provider="sec_edgar", dataset="companyfacts", provider_entity_id="synthetic-test",
        original_filename="fixture.json", request_identifier="/companyfacts/CIK0000000001.json",
        idempotency_key=key, retrieved_at=datetime.now(timezone.utc))
    manifest_id = repository.record_payload_manifest(**args)
    assert repository.record_payload_manifest(**args) == manifest_id
    changed_payload = LocalRawPayloadStore(tmp_path).put(f"different-{uuid4()}".encode())
    with pytest.raises(FundamentalIntegrityError):
        repository.record_payload_manifest(**{**args, "sha256": changed_payload.sha256,
            "payload_uri": changed_payload.uri, "byte_length": changed_payload.byte_length})
    common = dict(cik="0000000001", dataset="companyfacts", taxonomy="us-gaap", concept="Revenue",
        unit="USD", currency="USD", fiscal_period_start=None, fiscal_period_end=None,
        context_signature="FY")
    assert build_logical_fact_id(**common)[0] == build_logical_fact_id(**common)[0]


def test_raw_only_run_links_attempt_entity_and_payload_without_observations(
    postgres_collection_db, tmp_path
):
    _, factory = postgres_collection_db
    now = datetime.now(timezone.utc)
    cik = str(uuid4().int % 10_000_000_000).zfill(10)
    entity_id = repository.get_or_register_fundamental_entity(
        provider="sec_edgar",
        provider_entity_id=cik,
        entity_type="ISSUER",
        legal_name="Synthetic raw-only fixture",
    )
    attempt_id = repository.start_collection_attempt(
        provider="sec_edgar",
        dataset="sec_fundamentals",
        idempotency_key=f"raw-only-{uuid4()}",
        scope={"ciks": [cik], "observations_created": False},
        collector_version="sec-fundamental-collector/1",
        started_at=now,
    )
    repository.append_collection_attempt_event(
        attempt_id=attempt_id,
        event_key="entity-start",
        event_type="ENTITY_STARTED",
        fundamental_entity_id=entity_id,
        attempt_number=1,
        occurred_at=now,
    )

    store = LocalRawPayloadStore(tmp_path)
    payload_bytes = f'{{"cik":1,"entityName":"synthetic-{uuid4()}","facts":{{}}}}'.encode()
    stored = store.put(payload_bytes)
    assert store.put(payload_bytes) == stored
    manifest_id = repository.record_payload_manifest(
        sha256=stored.sha256,
        payload_uri=stored.uri,
        byte_length=stored.byte_length,
        provider="sec_edgar",
        dataset="companyfacts",
        fundamental_entity_id=entity_id,
        provider_entity_id=cik,
        original_filename=f"CIK{cik}.json",
        request_identifier=f"/api/xbrl/companyfacts/CIK{cik}.json",
        content_type="application/json",
        idempotency_key=f"raw-only-payload-{uuid4()}",
        retrieved_at=now,
    )
    with factory() as session:
        manifest = session.get(FundamentalPayloadManifestRecord, manifest_id)
        payload_object = session.get(
            FundamentalPayloadObjectRecord,
            manifest.object_id,
        )
        assert payload_object.payload_uri == stored.uri
        assert payload_object.sha256 == stored.sha256
        assert payload_object.byte_length == stored.byte_length
    valid_audit = store.audit_payloads({stored.sha256: stored.byte_length})
    assert valid_audit.missing_payload_hashes == ()
    assert valid_audit.corrupt_payload_hashes == ()

    orphan = store.put(b"unreferenced synthetic payload")
    with factory() as session:
        assert session.scalar(
            select(func.count()).select_from(FundamentalPayloadObjectRecord).where(
                FundamentalPayloadObjectRecord.sha256 == orphan.sha256
            )
        ) == 0
        assert session.scalar(
            select(func.count()).select_from(FundamentalPayloadManifestRecord).where(
                FundamentalPayloadManifestRecord.object_id
                == select(FundamentalPayloadObjectRecord.id).where(
                    FundamentalPayloadObjectRecord.sha256 == orphan.sha256
                ).scalar_subquery()
            )
        ) == 0
    orphan_audit = store.audit_payloads({stored.sha256: stored.byte_length})
    assert [path.name for path in orphan_audit.orphan_payloads] == [orphan.sha256]

    repository.append_collection_attempt_event(
        attempt_id=attempt_id,
        event_key="entity-succeeded",
        event_type="ENTITY_SUCCEEDED",
        fundamental_entity_id=entity_id,
        attempt_number=1,
        occurred_at=now,
        checkpoint={
            "cik": cik,
            "payload_manifest_ids": [str(manifest_id)],
        },
        payload_manifest_id=manifest_id,
    )
    run_id = repository.record_fundamental_collection_run(
        provider="sec_edgar",
        started_at=now,
        completed_at=now,
        status="SUCCEEDED",
        collector_version="sec-fundamental-collector/1",
        scope={"ciks": [cik], "observations_created": False},
        items=[{
            "fundamental_entity_id": entity_id,
            "status": "SUCCEEDED",
            "observation_count": 0,
            "attempted_at": now,
        }],
        attempt_id=attempt_id,
        payload_manifest_ids=[manifest_id],
        terminal_checkpoint={
            "status": "SUCCEEDED",
            "ciks": [cik],
            "payload_manifest_ids": [str(manifest_id)],
        },
    )

    with factory() as session:
        assert session.get(FundamentalCollectionRunRecord, run_id) is not None
        item = session.get(FundamentalCollectionRunItemRecord, (run_id, entity_id))
        assert item is not None
        assert item.observation_count == 0
        assert session.get(
            FundamentalCollectionRunPayloadRecord,
            (run_id, manifest_id, "response"),
        ) is not None
        terminal = session.scalar(
            select(FundamentalCollectionAttemptEventRecord).where(
                FundamentalCollectionAttemptEventRecord.attempt_id == attempt_id,
                FundamentalCollectionAttemptEventRecord.event_type == "COMPLETED",
            )
        )
        assert terminal is not None
        assert terminal.collection_run_id == run_id
        assert terminal.payload_manifest_id == manifest_id
        assert session.scalar(
            select(func.count()).select_from(FundamentalObservationRecord).where(
                FundamentalObservationRecord.fundamental_entity_id == entity_id
            )
        ) == 0

    # These bytes and DB rows belong to this test; the enclosing DB transaction rolls back.
    stored_path = (
        tmp_path
        / "objects"
        / "sha256"
        / stored.sha256[:2]
        / stored.sha256
    )
    stored_path.unlink()
    missing_audit = store.audit_payloads({stored.sha256: stored.byte_length})
    assert missing_audit.missing_payload_hashes == (stored.sha256,)
    with pytest.raises(FundamentalPersistenceError):
        repository.record_payload_manifest(
            sha256=stored.sha256,
            payload_uri=stored.uri,
            byte_length=stored.byte_length,
            provider="sec_edgar",
            dataset="companyfacts",
            fundamental_entity_id=entity_id,
            provider_entity_id=cik,
            original_filename=f"CIK{cik}.json",
            request_identifier=f"/api/xbrl/companyfacts/CIK{cik}.json",
            content_type="application/json",
            idempotency_key=f"missing-payload-{uuid4()}",
            retrieved_at=now,
        )


def test_entity_result_rolls_back_run_item_and_observation_on_db_constraint(postgres_collection_db):
    _, factory = postgres_collection_db
    now = datetime.now(timezone.utc)
    cik = str(uuid4().int % 10_000_000_000).zfill(10)
    entity_id = repository.register_fundamental_entity(provider="sec_edgar", provider_entity_id=cik,
        entity_type="ISSUER", legal_name="Synthetic rollback fixture")
    attempt_id = repository.start_collection_attempt(provider="sec_edgar", dataset="companyfacts",
        idempotency_key=f"rollback-{uuid4()}", scope={"entity": str(entity_id)},
        collector_version="test", started_at=now)
    repository.append_collection_attempt_event(attempt_id=attempt_id, event_key="rollback-start",
        event_type="ENTITY_STARTED", fundamental_entity_id=entity_id, attempt_number=1, occurred_at=now)
    record_id = f"rollback-{uuid4()}"
    forced_id = uuid4().int % 2_000_000_000 + 1
    observation = FundamentalObservationRecord(
        id=forced_id, fundamental_entity_id=entity_id, asset_id=None, provider="sec_edgar",
        source_type="COMPANY_FACTS", provider_dataset="companyfacts", provider_record_id=record_id,
        metric="fixture", source_metric="us-gaap:Fixture", taxonomy="us-gaap", xbrl_concept="Fixture",
        context_id="FY", value_numeric=Decimal("1"), value_text=None, unit="USD", currency="USD",
        fiscal_period_start=None, fiscal_period_end=None, period_type="UNKNOWN", form_type="10-K",
        accession_number=None, filed_at=None, accepted_at=None, published_at=None, available_at=now,
        pit_usable_at=None, pit_mode="OBSERVED", pit_policy_version=None, timestamp_precision="UNKNOWN",
        availability_basis="test_fixture", revision=1, supersedes_id=None, source_payload_uri=None,
        payload_hash=None, normalization_version="test-v1", quality="VALID", quality_reason=None,
        collection_run_id=None, created_at=now)
    logical_id, identity = build_logical_fact_id(cik=cik, dataset="companyfacts", taxonomy="us-gaap",
        concept="Fixture", unit="USD", currency="USD", fiscal_period_start=None,
        fiscal_period_end=None, context_signature="FY")
    with pytest.raises(FundamentalIntegrityError):
        repository.persist_entity_collection_result(attempt_id=attempt_id, provider="sec_edgar",
            fundamental_entity_id=entity_id, started_at=now, completed_at=now, status="SUCCEEDED",
            collector_version="test", observations=[observation], logical_lineage={record_id: {
                "logical_fact_id": logical_id, "logical_revision": 1, "identity_version": "v1",
                "identity_payload": identity, "supersedes_observation_id": forced_id}})
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(FundamentalCollectionRunRecord).where(
            FundamentalCollectionRunRecord.scope["attempt_id"].astext == str(attempt_id))) == 0
        assert session.scalar(select(func.count()).select_from(FundamentalObservationRecord).where(
            FundamentalObservationRecord.provider_record_id == record_id)) == 0

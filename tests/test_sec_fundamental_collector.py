from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest

from app.core.config import Settings
from app.services.fundamental_repository import (
    CollectionAttemptEvent,
    CollectionAttemptProgress,
)
from app.services.raw_payload_store import LocalRawPayloadStore, RawPayloadStoreError
from app.services.sec_edgar_client import SECEDGARClient
from app.services.sec_fundamental_collector import (
    SECCollectorError,
    SECFundamentalCollector,
)
from app.services.sec_collection_policy import (
    SEC_COLLECTOR_VERSION,
    SEC_DATASET,
    SEC_PROVIDER,
)


FIXTURES = Path(__file__).parent / "fixtures" / "sec_edgar"
USER_AGENT = "EvoTrade-Nexus/2.3 (test-contact@example.invalid)"
RECEIVED_AT = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)


class NoWaitLimiter:
    def acquire(self) -> None:
        return None


class FakeRepository:
    def __init__(self) -> None:
        self.attempts: dict[tuple[str, str, str], CollectionAttemptProgress] = {}
        self.entities: dict[str, UUID] = {}
        self.manifests: dict[str, tuple[UUID, dict[str, object]]] = {}
        self.runs: list[dict[str, object]] = []
        self.scopes: dict[tuple[str, str, str], dict[str, object]] = {}
        self.collector_versions: dict[tuple[str, str, str], str] = {}

    def start_collection_attempt(
        self, *, provider, dataset, idempotency_key, scope, collector_version,
        started_at=None,
    ):
        key = (provider, dataset, idempotency_key)
        if key not in self.attempts:
            attempt_id = uuid4()
            started = started_at or RECEIVED_AT
            self.attempts[key] = CollectionAttemptProgress(
                attempt_id=attempt_id,
                started_at=started,
                events=(
                    CollectionAttemptEvent(
                        event_type="STARTED",
                        event_key="start",
                        occurred_at=started,
                        fundamental_entity_id=None,
                        attempt_number=None,
                        checkpoint=None,
                        error_type=None,
                        error_summary=None,
                        collection_run_id=None,
                        payload_manifest_id=None,
                    ),
                ),
            )
            self.scopes[key] = scope
            self.collector_versions[key] = collector_version
        else:
            assert self.scopes[key] == scope
            assert self.collector_versions[key] == collector_version
        return self.attempts[key].attempt_id

    def get_collection_attempt_progress(self, *, provider, dataset, idempotency_key):
        return self.attempts.get((provider, dataset, idempotency_key))

    def append_collection_attempt_event(
        self, *, attempt_id, event_key, event_type, occurred_at=None,
        fundamental_entity_id=None, attempt_number=None, error_type=None,
        error_summary=None, checkpoint=None, collection_run_id=None,
        payload_manifest_id=None,
    ):
        for key, progress in self.attempts.items():
            if progress.attempt_id != attempt_id:
                continue
            if any(event.event_key == event_key for event in progress.events):
                return uuid4()
            event = CollectionAttemptEvent(
                event_type=event_type,
                event_key=event_key,
                occurred_at=occurred_at or RECEIVED_AT,
                fundamental_entity_id=fundamental_entity_id,
                attempt_number=attempt_number,
                checkpoint=checkpoint,
                error_type=error_type,
                error_summary=error_summary,
                collection_run_id=collection_run_id,
                payload_manifest_id=payload_manifest_id,
            )
            self.attempts[key] = CollectionAttemptProgress(
                attempt_id=progress.attempt_id,
                started_at=progress.started_at,
                events=progress.events + (event,),
            )
            return uuid4()
        raise AssertionError("attempt not found")

    def get_or_register_fundamental_entity(
        self, *, provider, provider_entity_id, entity_type, legal_name=None,
    ):
        assert provider == "sec_edgar"
        assert entity_type == "ISSUER"
        assert legal_name is None
        return self.entities.setdefault(provider_entity_id, uuid4())

    def record_payload_manifest(self, **values):
        key = values["idempotency_key"]
        if key not in self.manifests:
            self.manifests[key] = (uuid4(), values)
        else:
            assert self.manifests[key][1]["sha256"] == values["sha256"]
        return self.manifests[key][0]

    def record_fundamental_collection_run(self, **values):
        run_id = uuid4()
        self.runs.append({**values, "id": run_id})
        self.append_collection_attempt_event(
            attempt_id=values["attempt_id"],
            event_key="collection-run-terminal",
            event_type="FAILED" if values["status"] == "FAILED" else "COMPLETED",
            occurred_at=values["completed_at"],
            error_summary=values["error_summary"],
            checkpoint=values["terminal_checkpoint"],
            collection_run_id=run_id,
        )
        return run_id


def load_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def make_collector(
    tmp_path,
    handler,
    repository=None,
    *,
    approved_ciks="1",
):
    settings = Settings(
        _env_file=None,
        sec_user_agent=USER_AGENT,
        sec_request_timeout=1,
        sec_max_retries=0,
        sec_max_response_bytes=1024 * 1024,
        sec_approved_ciks=approved_ciks,
    )
    client = SECEDGARClient(
        settings=settings,
        transport=httpx.MockTransport(handler),
        rate_limiter=NoWaitLimiter(),
        now=lambda: RECEIVED_AT,
    )
    repo = repository or FakeRepository()
    collector = SECFundamentalCollector(
        client=client,
        raw_payload_store=LocalRawPayloadStore(tmp_path),
        repository=repo,
        now=lambda: RECEIVED_AT,
    )
    return collector, client, repo


def test_cik_allowlist_is_required_and_checked_before_side_effects(tmp_path):
    requests = []
    collector, client, repository = make_collector(
        tmp_path,
        lambda request: requests.append(request)
        or fixture_handler()(request),
        approved_ciks="",
    )
    with pytest.raises(SECCollectorError, match="allowlist is not configured"):
        collector.collect_ciks(["1"], idempotency_key="missing-allowlist")
    assert requests == []
    assert repository.attempts == {}
    client.close()


def test_unapproved_or_mixed_ciks_are_rejected_atomically(tmp_path):
    requests = []
    collector, client, repository = make_collector(
        tmp_path,
        lambda request: requests.append(request)
        or fixture_handler()(request),
        approved_ciks="1",
    )
    with pytest.raises(SECCollectorError, match="not in the approved"):
        collector.collect_ciks(["1", "2"], idempotency_key="mixed-allowlist")
    assert requests == []
    assert repository.attempts == {}
    client.close()


def test_invalid_cik_is_rejected_before_collection_side_effects(tmp_path):
    requests = []
    collector, client, repository = make_collector(
        tmp_path,
        lambda request: requests.append(request)
        or fixture_handler()(request),
        approved_ciks="1",
    )
    with pytest.raises(ValueError, match="CIK"):
        collector.collect_ciks(["not-a-cik"], idempotency_key="invalid-cik")
    assert requests == []
    assert repository.attempts == {}
    client.close()


def fixture_handler(*, wrong_cik_for: set[str] | None = None):
    bodies = {
        "/submissions/CIK0000000001.json": load_bytes(
            "submissions_CIK0000000001.json"
        ),
        "/submissions/CIK0000000001-submissions-001.json": load_bytes(
            "submissions_CIK0000000001-001.json"
        ),
        "/api/xbrl/companyfacts/CIK0000000001.json": load_bytes(
            "companyfacts_CIK0000000001.json"
        ),
        "/files/company_tickers.json": load_bytes("company_tickers.json"),
    }

    def handler(request):
        path = request.url.path
        if path.endswith(".json") and path.startswith("/submissions/CIK"):
            requested_cik = path.split("CIK", 1)[1][:10]
            if requested_cik in (wrong_cik_for or set()):
                body = bodies["/submissions/CIK0000000001.json"]
            else:
                body = bodies.get(path)
        elif path.startswith("/api/xbrl/companyfacts/"):
            requested_cik = path.rsplit("CIK", 1)[1][:10]
            if requested_cik in (wrong_cik_for or set()):
                body = bodies["/api/xbrl/companyfacts/CIK0000000001.json"]
            else:
                body = bodies.get(path)
        else:
            body = bodies.get(path)
        if body is None:
            return httpx.Response(404, content=b"not found")
        return httpx.Response(
            200,
            content=body,
            headers={"content-type": "application/json"},
        )

    return handler


def test_collector_preserves_raw_payloads_filters_filings_and_reuses_success(
    tmp_path,
):
    requests = []

    def handler(request):
        requests.append(request)
        return fixture_handler()(request)

    collector, client, repository = make_collector(tmp_path, handler)
    try:
        result = collector.collect_ciks(["1"], idempotency_key="run-one")
        assert result.status == "SUCCEEDED"
        assert len(result.entities) == 1
        entity = result.entities[0]
        assert entity.cik == "0000000001"
        assert entity.entity_name == "Synthetic Issuer One"
        assert {filing.form_type for filing in entity.filings} == {
            "10-K",
            "10-Q",
            "10-K/A",
            "10-Q/A",
        }
        assert len(entity.filings) == 5
        assert entity.company_facts is not None
        assert entity.company_facts == json.loads(
            load_bytes("companyfacts_CIK0000000001.json")
        )
        assert set(entity.company_facts["facts"]) == {
            "us-gaap",
            "synthetic-taxonomy",
        }
        assert entity.company_facts_sha256 == hashlib.sha256(
            load_bytes("companyfacts_CIK0000000001.json")
        ).hexdigest()
        assert len(result.payload_manifest_ids) == 3
        assert len(repository.manifests) == 3
        assert repository.runs[0]["items"][0]["observation_count"] == 0
        assert repository.runs[0]["payload_manifest_ids"] == result.payload_manifest_ids
        assert len(requests) == 3

        payloads = {
            load_bytes("submissions_CIK0000000001.json"),
            load_bytes("submissions_CIK0000000001-001.json"),
            load_bytes("companyfacts_CIK0000000001.json"),
        }
        for payload in payloads:
            digest = hashlib.sha256(payload).hexdigest()
            stored_path = (
                tmp_path
                / "objects"
                / "sha256"
                / digest[:2]
                / digest
            )
            assert stored_path.read_bytes() == payload

        replay = collector.collect_ciks(["0000000001"], idempotency_key="run-one")
        assert replay.cached is True
        assert replay.collection_run_id == result.collection_run_id
        assert len(requests) == 3
        assert len(repository.manifests) == 3
        assert len(repository.runs) == 1
    finally:
        client.close()


def test_ticker_resolution_returns_candidates_without_registering_entities(tmp_path):
    collector, client, repository = make_collector(
        tmp_path, fixture_handler()
    )
    try:
        result = collector.resolve_ticker_candidates(
            " syn ",
            expected_company_name="synthetic issuer one",
            idempotency_key="ticker-one",
        )
        assert result.status == "SUCCEEDED"
        assert [(candidate.cik, candidate.title) for candidate in result.candidates] == [
            ("0000000001", "Synthetic Issuer One")
        ]
        assert repository.entities == {}
        assert len(repository.manifests) == 1
    finally:
        client.close()


def test_resume_reuses_successful_entity_checkpoint_without_http(tmp_path):
    repository = FakeRepository()
    cik = "0000000001"
    idempotency_key = "resume-run"
    scope = {
        "operation": "raw_fundamental_collection",
        "ciks": [cik],
        "forms": ["10-K", "10-K/A", "10-Q", "10-Q/A"],
        "additional_submissions": True,
        "observations_created": False,
    }
    attempt_id = repository.start_collection_attempt(
        provider=SEC_PROVIDER,
        dataset=SEC_DATASET,
        idempotency_key=idempotency_key,
        scope=scope,
        collector_version=SEC_COLLECTOR_VERSION,
        started_at=RECEIVED_AT,
    )
    entity_id = repository.get_or_register_fundamental_entity(
        provider=SEC_PROVIDER,
        provider_entity_id=cik,
        entity_type="ISSUER",
    )
    manifest_id = uuid4()
    repository.manifests["existing-payload"] = (manifest_id, {})
    repository.append_collection_attempt_event(
        attempt_id=attempt_id,
        event_key="entity:1:start",
        event_type="ENTITY_STARTED",
        occurred_at=RECEIVED_AT,
        fundamental_entity_id=entity_id,
        attempt_number=1,
        checkpoint={"cik": cik},
    )
    repository.append_collection_attempt_event(
        attempt_id=attempt_id,
        event_key="entity:1:outcome",
        event_type="ENTITY_SUCCEEDED",
        occurred_at=RECEIVED_AT,
        fundamental_entity_id=entity_id,
        attempt_number=1,
        checkpoint={
            "cik": cik,
            "entity_name": "Synthetic Issuer One",
            "filings_count": 5,
            "company_facts_sha256": "a" * 64,
            "payload_manifest_ids": [str(manifest_id)],
        },
        payload_manifest_id=manifest_id,
    )

    def unexpected_request(_request):
        raise AssertionError("resume should reuse the successful entity checkpoint")

    collector, client, _ = make_collector(
        tmp_path, unexpected_request, repository=repository
    )
    try:
        result = collector.collect_ciks(["1"], idempotency_key=idempotency_key)
        assert result.status == "SUCCEEDED"
        assert result.cached is True
        assert result.payload_manifest_ids == (manifest_id,)
        assert result.entities[0].cached is True
        assert result.entities[0].payload_manifest_ids == (manifest_id,)
        assert len(repository.runs) == 1
    finally:
        client.close()


def test_cik_mismatch_is_entity_failure_and_collection_is_partial(tmp_path):
    requests = []

    def handler(request):
        requests.append(request)
        return fixture_handler(wrong_cik_for={"0000000002"})(request)

    collector, client, repository = make_collector(
        tmp_path, handler, approved_ciks="1,2"
    )
    try:
        result = collector.collect_ciks(["1", "2"], idempotency_key="partial-run")
        assert result.status == "PARTIAL"
        assert [entity.status for entity in result.entities] == [
            "SUCCEEDED",
            "FAILED",
        ]
        failed = result.entities[1]
        assert failed.cik == "0000000002"
        assert failed.error_type == "SECResponseValidationError"
        assert len(result.payload_manifest_ids) == 3
        assert len(repository.runs) == 1
        assert len(requests) == 5
    finally:
        client.close()


def test_payload_store_failure_is_not_reported_as_success(tmp_path, monkeypatch):
    collector, client, repository = make_collector(
        tmp_path, fixture_handler()
    )
    def fail_put(payload):
        assert isinstance(payload, bytes)
        raise RawPayloadStoreError("synthetic store failure")

    monkeypatch.setattr(collector.raw_payload_store, "put", fail_put)
    try:
        result = collector.collect_ciks(["1"], idempotency_key="store-failure")
        assert result.status == "FAILED"
        assert result.entities[0].status == "FAILED"
        assert result.entities[0].error_type == "RawPayloadStoreError"
        assert repository.manifests == {}
    finally:
        client.close()

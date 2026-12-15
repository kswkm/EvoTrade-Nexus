"""SEC raw-payload collection orchestration without XBRL normalization."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol
from urllib.parse import urlsplit
from uuid import UUID

from app.services import fundamental_repository as default_repository
from app.services.fundamental_repository import (
    CollectionAttemptEvent,
    CollectionAttemptProgress,
    FundamentalIntegrityError,
    FundamentalPersistenceError,
)
from app.services.raw_payload_store import (
    LocalRawPayloadStore,
    RawPayloadStoreError,
    StoredPayload,
)
from app.services.sec_collection_policy import (
    MAX_ENTITY_ATTEMPTS,
    SEC_COLLECTOR_VERSION,
    SEC_DATASET,
    SEC_PROVIDER,
    SECCollectionPolicyError,
    normalize_cik,
    normalize_cik_allowlist,
    normalize_company_name,
    normalize_ticker,
    payload_idempotency_key,
)
from app.services.sec_edgar_client import SECEDGARClient, SECResponse
from app.services.sec_filing_resolver import (
    SECFilingMetadata,
    SECFilingResolutionError,
    SECTickerCandidate,
    additional_submissions_filenames,
    resolve_allowed_filings,
    resolve_ticker_candidates as resolve_ticker_mapping,
)
from app.services.sec_response_validator import SECClientError


class SECCollectorError(RuntimeError):
    """SEC collection could not be completed safely."""


@dataclass(frozen=True)
class SECTickerResolutionResult:
    ticker: str
    expected_company_name: str | None
    candidates: tuple[SECTickerCandidate, ...]
    attempt_id: UUID
    collection_run_id: UUID
    payload_manifest_id: UUID | None
    status: str
    error_type: str | None = None
    error_summary: str | None = None
    cached: bool = False


@dataclass(frozen=True)
class SECEntityCollectionResult:
    cik: str
    fundamental_entity_id: UUID
    status: str
    entity_name: str | None
    filings: tuple[SECFilingMetadata, ...]
    company_facts: dict[str, Any] | None
    company_facts_sha256: str | None
    payload_manifest_ids: tuple[UUID, ...]
    attempted_at: datetime
    error_type: str | None = None
    error_summary: str | None = None
    cached: bool = False


@dataclass(frozen=True)
class SECCollectionResult:
    status: str
    attempt_id: UUID
    collection_run_id: UUID
    entities: tuple[SECEntityCollectionResult, ...]
    payload_manifest_ids: tuple[UUID, ...]
    error_summary: str | None = None
    cached: bool = False


class SECCollectorRepository(Protocol):
    def start_collection_attempt(
        self, *, provider: str, dataset: str, idempotency_key: str,
        scope: dict[str, Any], collector_version: str,
        started_at: datetime | None = None,
    ) -> UUID: ...

    def get_collection_attempt_progress(
        self, *, provider: str, dataset: str, idempotency_key: str
    ) -> CollectionAttemptProgress | None: ...

    def append_collection_attempt_event(
        self, *, attempt_id: UUID, event_key: str, event_type: str,
        occurred_at: datetime | None = None,
        fundamental_entity_id: UUID | None = None,
        attempt_number: int | None = None, error_type: str | None = None,
        error_summary: str | None = None, checkpoint: dict[str, Any] | None = None,
        collection_run_id: UUID | None = None,
        payload_manifest_id: UUID | None = None,
    ) -> UUID: ...

    def get_or_register_fundamental_entity(
        self, *, provider: str, provider_entity_id: str,
        entity_type: str, legal_name: str | None = None,
    ) -> UUID: ...

    def record_payload_manifest(
        self, *, sha256: str, payload_uri: str, byte_length: int,
        provider: str, dataset: str, original_filename: str,
        request_identifier: str, retrieved_at: datetime,
        fundamental_entity_id: UUID | None = None,
        provider_entity_id: str | None = None,
        accession_number: str | None = None, content_type: str | None = None,
        idempotency_key: str | None = None,
    ) -> UUID: ...

    def record_fundamental_collection_run(
        self, *, provider: str, started_at: datetime, completed_at: datetime,
        status: str, collector_version: str, scope: dict[str, Any],
        items: Iterable[dict[str, Any]], payload_hash: str | None = None,
        error_summary: str | None = None, created_at: datetime | None = None,
        attempt_id: UUID | None = None,
        payload_manifest_ids: Iterable[UUID] = (),
        terminal_checkpoint: dict[str, Any] | None = None,
    ) -> UUID: ...


_COLLECTION_ERRORS = (
    SECCollectorError,
    SECClientError,
    RawPayloadStoreError,
    FundamentalIntegrityError,
    FundamentalPersistenceError,
    SECCollectionPolicyError,
    SECFilingResolutionError,
)
_TERMINAL_EVENT_TYPES = frozenset({"COMPLETED", "FAILED", "CANCELLED"})
_ACTIVE_ENTITY_EVENT_TYPES = frozenset({"ENTITY_STARTED", "ENTITY_RETRY"})
_ENTITY_OUTCOME_EVENT_TYPES = frozenset({
    "ENTITY_SUCCEEDED", "ENTITY_FAILED", "ENTITY_SKIPPED",
})


class SECFundamentalCollector:
    def __init__(
        self,
        *,
        client: SECEDGARClient,
        raw_payload_store: LocalRawPayloadStore,
        repository: SECCollectorRepository = default_repository,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ):
        self.client = client
        self.raw_payload_store = raw_payload_store
        self.repository = repository
        self._clock = now
        try:
            self._approved_ciks = normalize_cik_allowlist(
                client.settings.sec_approved_ciks
            )
        except SECCollectionPolicyError as exc:
            raise SECCollectorError("configured SEC CIK allowlist is invalid") from exc
        if client.settings.app_env == "production":
            if not self._approved_ciks:
                raise SECCollectorError(
                    "SEC CIK allowlist must be configured before production collection"
                )
            configured_store = LocalRawPayloadStore.from_settings(client.settings)
            if (
                raw_payload_store.root != configured_store.root
                or raw_payload_store.max_bytes != configured_store.max_bytes
            ):
                raise SECCollectorError(
                    "production payload store must match the configured root and quota"
                )

    def resolve_ticker_candidates(
        self,
        ticker: str,
        *,
        idempotency_key: str,
        expected_company_name: str | None = None,
    ) -> SECTickerResolutionResult:
        normalized_ticker = normalize_ticker(ticker)
        normalized_name = (
            None
            if expected_company_name is None
            else normalize_company_name(expected_company_name)
        )
        scope = {
            "operation": "ticker_resolution",
            "ticker": normalized_ticker,
            "expected_company_name": normalized_name,
            "historical_master": False,
        }
        progress, resumed = self._begin_attempt(
            dataset="company_tickers", idempotency_key=idempotency_key, scope=scope
        )
        terminal = self._terminal_event(progress)
        if terminal is not None:
            return self._cached_ticker_resolution(
                normalized_ticker, normalized_name, progress, terminal
            )

        manifest_id: UUID | None = None
        candidates: tuple[SECTickerCandidate, ...] = ()
        error: Exception | None = None
        try:
            response = self.client.get_company_tickers()
            payload = self._json_payload(response)
            manifest_id, _ = self._store_response(
                response=response,
                dataset="company_tickers",
                fundamental_entity_id=None,
                provider_entity_id=None,
            )
            candidates = resolve_ticker_mapping(
                payload, normalized_ticker, expected_company_name=normalized_name
            )
        except _COLLECTION_ERRORS as exc:
            error = exc

        status = "FAILED" if error is not None else "SUCCEEDED"
        error_type, error_summary = self._safe_error(error) if error is not None else (None, None)
        checkpoint = {
            "status": status,
            "ticker": normalized_ticker,
            "expected_company_name": normalized_name,
            "candidates": [
                {"cik": item.cik, "ticker": item.ticker, "title": item.title}
                for item in candidates
            ],
            "payload_manifest_ids": [] if manifest_id is None else [str(manifest_id)],
            "error_type": error_type,
            "error_summary": error_summary,
        }
        run_id = self.repository.record_fundamental_collection_run(
            provider=SEC_PROVIDER,
            started_at=progress.started_at,
            completed_at=self._now(),
            status=status,
            collector_version=SEC_COLLECTOR_VERSION,
            scope=scope,
            items=[],
            error_summary=error_summary,
            attempt_id=progress.attempt_id,
            payload_manifest_ids=() if manifest_id is None else (manifest_id,),
            terminal_checkpoint=checkpoint,
        )
        return SECTickerResolutionResult(
            ticker=normalized_ticker,
            expected_company_name=normalized_name,
            candidates=candidates,
            attempt_id=progress.attempt_id,
            collection_run_id=run_id,
            payload_manifest_id=manifest_id,
            status=status,
            error_type=error_type,
            error_summary=error_summary,
            cached=resumed,
        )

    def collect_ciks(
        self,
        ciks: Iterable[str | int],
        *,
        idempotency_key: str,
    ) -> SECCollectionResult:
        if not self._approved_ciks:
            raise SECCollectorError("SEC CIK allowlist is not configured")
        normalized_ciks = tuple(sorted({normalize_cik(cik) for cik in ciks}))
        if not normalized_ciks:
            raise SECCollectorError("at least one CIK is required")
        if not set(normalized_ciks).issubset(self._approved_ciks):
            raise SECCollectorError(
                "one or more requested CIKs are not in the approved SEC CIK allowlist"
            )
        scope = {
            "operation": "raw_fundamental_collection",
            "ciks": list(normalized_ciks),
            "forms": sorted({
                "10-K", "10-Q", "10-K/A", "10-Q/A",
            }),
            "additional_submissions": True,
            "observations_created": False,
        }
        progress, resumed = self._begin_attempt(
            dataset=SEC_DATASET, idempotency_key=idempotency_key, scope=scope
        )
        terminal = self._terminal_event(progress)
        if terminal is not None:
            return self._cached_collection(progress, terminal)

        latest_by_entity = self._latest_entity_events(progress.events)
        results: list[SECEntityCollectionResult] = []
        for cik in normalized_ciks:
            entity_id = self.repository.get_or_register_fundamental_entity(
                provider=SEC_PROVIDER,
                provider_entity_id=cik,
                entity_type="ISSUER",
            )
            previous = latest_by_entity.get(entity_id)
            if previous is not None and previous.event_type == "ENTITY_SUCCEEDED":
                results.append(self._cached_entity(previous))
                continue
            if previous is not None and previous.event_type == "ENTITY_FAILED":
                last_attempt = previous.attempt_number or 1
                if last_attempt >= MAX_ENTITY_ATTEMPTS:
                    results.append(self._cached_entity(previous))
                    continue
                attempt_number = last_attempt + 1
                event_type = "ENTITY_RETRY"
            elif previous is not None and previous.event_type == "INTERRUPTED":
                previous_number = previous.attempt_number or 1
                if previous_number >= MAX_ENTITY_ATTEMPTS:
                    results.append(self._interrupted_entity(cik, entity_id, previous))
                    continue
                attempt_number = previous_number + 1
                event_type = "ENTITY_RETRY"
            elif previous is not None and previous.event_type in _ACTIVE_ENTITY_EVENT_TYPES:
                previous_number = previous.attempt_number or 1
                self.repository.append_collection_attempt_event(
                    attempt_id=progress.attempt_id,
                    event_key=f"entity:{entity_id}:{previous_number}:interrupted",
                    event_type="INTERRUPTED",
                    occurred_at=self._now(),
                    fundamental_entity_id=entity_id,
                    attempt_number=previous_number,
                    checkpoint={"cik": cik, "reason": "process_interruption"},
                )
                if previous_number >= MAX_ENTITY_ATTEMPTS:
                    results.append(self._interrupted_entity(cik, entity_id, previous))
                    continue
                attempt_number = previous_number + 1
                event_type = "ENTITY_RETRY"
            else:
                attempt_number = 1
                event_type = "ENTITY_STARTED"

            self.repository.append_collection_attempt_event(
                attempt_id=progress.attempt_id,
                event_key=f"entity:{entity_id}:{attempt_number}:start",
                event_type=event_type,
                occurred_at=self._now(),
                fundamental_entity_id=entity_id,
                attempt_number=attempt_number,
                checkpoint={"cik": cik},
            )
            result = self._collect_entity(
                cik=cik,
                fundamental_entity_id=entity_id,
            )
            outcome_event = "ENTITY_SUCCEEDED" if result.status == "SUCCEEDED" else "ENTITY_FAILED"
            checkpoint = {
                "cik": cik,
                "entity_name": result.entity_name,
                "filings_count": len(result.filings),
                "company_facts_sha256": result.company_facts_sha256,
                "payload_manifest_ids": [
                    str(manifest_id) for manifest_id in result.payload_manifest_ids
                ],
                "error_type": result.error_type,
                "error_summary": result.error_summary,
            }
            self.repository.append_collection_attempt_event(
                attempt_id=progress.attempt_id,
                event_key=f"entity:{entity_id}:{attempt_number}:outcome",
                event_type=outcome_event,
                occurred_at=result.attempted_at,
                fundamental_entity_id=entity_id,
                attempt_number=attempt_number,
                error_type=result.error_type,
                error_summary=result.error_summary,
                checkpoint=checkpoint,
                payload_manifest_id=(
                    result.payload_manifest_ids[0]
                    if result.payload_manifest_ids else None
                ),
            )
            results.append(result)

        successes = sum(result.status == "SUCCEEDED" for result in results)
        failures = len(results) - successes
        status = (
            "SUCCEEDED" if failures == 0
            else "PARTIAL" if successes
            else "FAILED"
        )
        errors = [
            f"{item.cik}: {item.error_summary}"
            for item in results
            if item.error_summary
        ]
        error_summary = "; ".join(errors)[:4000] or None
        manifest_ids = self._unique_manifest_ids(
            manifest_id for result in results for manifest_id in result.payload_manifest_ids
        )
        completed_at = self._now()
        run_items = [
            {
                "fundamental_entity_id": item.fundamental_entity_id,
                "status": item.status,
                "observation_count": 0,
                "error_detail": item.error_summary,
                "attempted_at": item.attempted_at,
            }
            for item in results
        ]
        terminal_checkpoint = {
            "status": status,
            "ciks": list(normalized_ciks),
            "payload_manifest_ids": [str(item) for item in manifest_ids],
            "error_summary": error_summary,
        }
        run_id = self.repository.record_fundamental_collection_run(
            provider=SEC_PROVIDER,
            started_at=progress.started_at,
            completed_at=completed_at,
            status=status,
            collector_version=SEC_COLLECTOR_VERSION,
            scope=scope,
            items=run_items,
            error_summary=error_summary,
            attempt_id=progress.attempt_id,
            payload_manifest_ids=manifest_ids,
            terminal_checkpoint=terminal_checkpoint,
        )
        return SECCollectionResult(
            status=status,
            attempt_id=progress.attempt_id,
            collection_run_id=run_id,
            entities=tuple(results),
            payload_manifest_ids=manifest_ids,
            error_summary=error_summary,
            cached=resumed,
        )

    def _collect_entity(
        self, *, cik: str, fundamental_entity_id: UUID
    ) -> SECEntityCollectionResult:
        attempted_at = self._now()
        manifest_ids: list[UUID] = []
        errors: list[Exception] = []
        entity_name: str | None = None
        filings: tuple[SECFilingMetadata, ...] = ()
        company_facts: dict[str, Any] | None = None
        company_facts_sha256: str | None = None
        submissions_response: SECResponse | None = None
        submissions_payload: dict[str, Any] | None = None
        additional_payloads: list[tuple[str, Mapping[str, Any], datetime]] = []

        try:
            submissions_response = self.client.get_submissions(cik)
            submissions_payload = self._json_payload(submissions_response)
            manifest_id, _ = self._store_response(
                response=submissions_response,
                dataset="submissions",
                fundamental_entity_id=fundamental_entity_id,
                provider_entity_id=cik,
            )
            manifest_ids.append(manifest_id)
            entity_name = submissions_payload.get("name")
            if not isinstance(entity_name, str) or not entity_name.strip():
                raise SECFilingResolutionError("submissions response has no issuer name")
        except _COLLECTION_ERRORS as exc:
            errors.append(exc)

        if submissions_payload is not None and submissions_response is not None:
            try:
                filenames = additional_submissions_filenames(submissions_payload)
            except SECFilingResolutionError as exc:
                errors.append(exc)
                filenames = ()
            for filename in filenames:
                try:
                    response = self.client.get_additional_submissions(cik, filename)
                    payload = self._json_payload(response)
                    manifest_id, _ = self._store_response(
                        response=response,
                        dataset="submissions",
                        fundamental_entity_id=fundamental_entity_id,
                        provider_entity_id=cik,
                    )
                    manifest_ids.append(manifest_id)
                    additional_payloads.append((filename, payload, response.received_at))
                except _COLLECTION_ERRORS as exc:
                    errors.append(exc)
            try:
                filings = resolve_allowed_filings(
                    submissions_payload,
                    expected_cik=cik,
                    submissions_received_at=submissions_response.received_at,
                    additional_payloads=additional_payloads,
                )
            except SECFilingResolutionError as exc:
                errors.append(exc)
                filings = ()

        try:
            facts_response = self.client.get_company_facts(cik)
            company_facts = self._json_payload(facts_response)
            manifest_id, _ = self._store_response(
                response=facts_response,
                dataset="companyfacts",
                fundamental_entity_id=fundamental_entity_id,
                provider_entity_id=cik,
            )
            manifest_ids.append(manifest_id)
            company_facts_sha256 = facts_response.sha256
        except _COLLECTION_ERRORS as exc:
            errors.append(exc)

        status = "FAILED" if errors else "SUCCEEDED"
        error_type, error_summary = self._combine_errors(errors)
        return SECEntityCollectionResult(
            cik=cik,
            fundamental_entity_id=fundamental_entity_id,
            status=status,
            entity_name=entity_name,
            filings=filings,
            company_facts=company_facts,
            company_facts_sha256=company_facts_sha256,
            payload_manifest_ids=self._unique_manifest_ids(manifest_ids),
            attempted_at=attempted_at,
            error_type=error_type,
            error_summary=error_summary,
        )

    def _store_response(
        self,
        *,
        response: SECResponse,
        dataset: str,
        fundamental_entity_id: UUID | None,
        provider_entity_id: str | None,
    ) -> tuple[UUID, StoredPayload]:
        stored = self.raw_payload_store.put(response.body)
        if stored.sha256 != response.sha256 or stored.byte_length != response.response_size:
            raise RawPayloadStoreError("stored payload does not match the SEC response digest or size")
        parsed_url = urlsplit(response.request_url)
        if (
            parsed_url.query
            or parsed_url.fragment
            or parsed_url.username is not None
            or parsed_url.password is not None
            or not parsed_url.path.startswith("/")
        ):
            raise SECCollectorError("SEC response URL cannot be used as a safe manifest identifier")
        filename = parsed_url.path.rsplit("/", 1)[-1]
        manifest_id = self.repository.record_payload_manifest(
            sha256=stored.sha256,
            payload_uri=stored.uri,
            byte_length=stored.byte_length,
            provider=SEC_PROVIDER,
            dataset=dataset,
            fundamental_entity_id=fundamental_entity_id,
            provider_entity_id=provider_entity_id,
            original_filename=filename,
            content_type=response.content_type,
            request_identifier=parsed_url.path,
            idempotency_key=payload_idempotency_key(
                dataset=dataset,
                request_identifier=parsed_url.path,
                sha256=stored.sha256,
            ),
            retrieved_at=response.received_at,
        )
        return manifest_id, stored

    @staticmethod
    def _json_payload(response: SECResponse) -> dict[str, Any]:
        if response.json_data is None:
            raise SECCollectorError("SEC JSON endpoint returned no parsed JSON object")
        return response.json_data

    def _begin_attempt(
        self, *, dataset: str, idempotency_key: str, scope: dict[str, Any]
    ) -> tuple[CollectionAttemptProgress, bool]:
        self.repository.start_collection_attempt(
            provider=SEC_PROVIDER,
            dataset=dataset,
            idempotency_key=idempotency_key,
            scope=scope,
            collector_version=SEC_COLLECTOR_VERSION,
            started_at=self._now(),
        )
        progress = self.repository.get_collection_attempt_progress(
            provider=SEC_PROVIDER,
            dataset=dataset,
            idempotency_key=idempotency_key,
        )
        if progress is None:
            raise SECCollectorError("collection attempt could not be read after creation")
        if self._terminal_event(progress) is not None:
            return progress, False
        resumed = len(progress.events) > 1
        if resumed:
            resume_number = sum(event.event_type == "RESUMED" for event in progress.events) + 1
            self.repository.append_collection_attempt_event(
                attempt_id=progress.attempt_id,
                event_key=f"resume:{resume_number}",
                event_type="RESUMED",
                occurred_at=self._now(),
                checkpoint={"resume_number": resume_number},
            )
            progress = self.repository.get_collection_attempt_progress(
                provider=SEC_PROVIDER,
                dataset=dataset,
                idempotency_key=idempotency_key,
            )
            if progress is None:
                raise SECCollectorError("resumed collection attempt could not be read")
        return progress, resumed

    def _finish_run(
        self,
        *,
        progress: CollectionAttemptProgress,
        status: str,
        scope: dict[str, Any],
        items: Iterable[dict[str, Any]],
        payload_manifest_ids: Iterable[UUID],
        error_summary: str | None,
        terminal_checkpoint: dict[str, Any],
    ) -> UUID:
        return self.repository.record_fundamental_collection_run(
            provider=SEC_PROVIDER,
            started_at=progress.started_at,
            completed_at=self._now(),
            status=status,
            collector_version=SEC_COLLECTOR_VERSION,
            scope=scope,
            items=items,
            error_summary=error_summary,
            attempt_id=progress.attempt_id,
            payload_manifest_ids=payload_manifest_ids,
            terminal_checkpoint=terminal_checkpoint,
        )

    @staticmethod
    def _terminal_event(
        progress: CollectionAttemptProgress,
    ) -> CollectionAttemptEvent | None:
        if progress.events and progress.events[-1].event_type in _TERMINAL_EVENT_TYPES:
            return progress.events[-1]
        return None

    @staticmethod
    def _latest_entity_events(
        events: Iterable[CollectionAttemptEvent],
    ) -> dict[UUID, CollectionAttemptEvent]:
        latest: dict[UUID, CollectionAttemptEvent] = {}
        for event in events:
            if event.fundamental_entity_id is not None:
                latest[event.fundamental_entity_id] = event
        return latest

    def _cached_ticker_resolution(
        self,
        ticker: str,
        expected_company_name: str | None,
        progress: CollectionAttemptProgress,
        terminal: CollectionAttemptEvent,
    ) -> SECTickerResolutionResult:
        checkpoint = terminal.checkpoint or {}
        candidates = tuple(
            SECTickerCandidate(
                cik=item["cik"], ticker=item["ticker"], title=item["title"]
            )
            for item in checkpoint.get("candidates", [])
            if isinstance(item, dict)
            and all(isinstance(item.get(key), str) for key in ("cik", "ticker", "title"))
        )
        manifest_ids = self._checkpoint_manifest_ids(checkpoint)
        return SECTickerResolutionResult(
            ticker=ticker,
            expected_company_name=expected_company_name,
            candidates=candidates,
            attempt_id=progress.attempt_id,
            collection_run_id=self._terminal_run_id(terminal),
            payload_manifest_id=manifest_ids[0] if manifest_ids else None,
            status=checkpoint.get("status", "FAILED"),
            error_type=checkpoint.get("error_type"),
            error_summary=checkpoint.get("error_summary"),
            cached=True,
        )

    def _cached_collection(
        self,
        progress: CollectionAttemptProgress,
        terminal: CollectionAttemptEvent,
    ) -> SECCollectionResult:
        latest = self._latest_entity_events(progress.events)
        entities = tuple(
            self._cached_entity(event)
            for event in latest.values()
            if event.event_type in _ENTITY_OUTCOME_EVENT_TYPES
            or event.event_type == "INTERRUPTED"
        )
        checkpoint = terminal.checkpoint or {}
        manifest_ids = self._unique_manifest_ids(
            self._checkpoint_manifest_ids(checkpoint)
            + tuple(
                manifest_id
                for entity in entities
                for manifest_id in entity.payload_manifest_ids
            )
        )
        return SECCollectionResult(
            status=checkpoint.get("status", "FAILED"),
            attempt_id=progress.attempt_id,
            collection_run_id=self._terminal_run_id(terminal),
            entities=entities,
            payload_manifest_ids=manifest_ids,
            error_summary=checkpoint.get("error_summary"),
            cached=True,
        )

    def _cached_entity(
        self, event: CollectionAttemptEvent
    ) -> SECEntityCollectionResult:
        checkpoint = event.checkpoint or {}
        cik = checkpoint.get("cik")
        if not isinstance(cik, str):
            raise SECCollectorError("collection checkpoint has no valid CIK")
        if event.fundamental_entity_id is None:
            raise SECCollectorError("entity outcome event has no fundamental entity ID")
        error_type = checkpoint.get("error_type") or event.error_type
        error_summary = checkpoint.get("error_summary") or event.error_summary
        if event.event_type == "INTERRUPTED":
            error_type = error_type or "SECCollectionInterrupted"
            error_summary = error_summary or "entity attempt was interrupted after the retry limit"
        return SECEntityCollectionResult(
            cik=cik,
            fundamental_entity_id=event.fundamental_entity_id,
            status="SUCCEEDED" if event.event_type == "ENTITY_SUCCEEDED" else "FAILED",
            entity_name=checkpoint.get("entity_name"),
            filings=(),
            company_facts=None,
            company_facts_sha256=checkpoint.get("company_facts_sha256"),
            payload_manifest_ids=self._checkpoint_manifest_ids(checkpoint),
            attempted_at=event.occurred_at,
            error_type=error_type,
            error_summary=error_summary,
            cached=True,
        )

    def _interrupted_entity(
        self, cik: str, entity_id: UUID, event: CollectionAttemptEvent
    ) -> SECEntityCollectionResult:
        return SECEntityCollectionResult(
            cik=cik,
            fundamental_entity_id=entity_id,
            status="FAILED",
            entity_name=None,
            filings=(),
            company_facts=None,
            company_facts_sha256=None,
            payload_manifest_ids=(),
            attempted_at=event.occurred_at,
            error_type="SECCollectionInterrupted",
            error_summary="entity attempt was interrupted after the retry limit",
            cached=True,
        )

    @staticmethod
    def _checkpoint_manifest_ids(checkpoint: Mapping[str, Any]) -> tuple[UUID, ...]:
        values = checkpoint.get("payload_manifest_ids", [])
        if not isinstance(values, list):
            return ()
        result: list[UUID] = []
        for value in values:
            if not isinstance(value, str):
                continue
            try:
                result.append(UUID(value))
            except ValueError:
                continue
        return tuple(result)

    @staticmethod
    def _terminal_run_id(event: CollectionAttemptEvent) -> UUID:
        if event.collection_run_id is None:
            raise SECCollectorError("terminal attempt event has no collection run ID")
        return event.collection_run_id

    @staticmethod
    def _unique_manifest_ids(values: Iterable[UUID]) -> tuple[UUID, ...]:
        return tuple(dict.fromkeys(values))

    @staticmethod
    def _safe_error(error: Exception) -> tuple[str, str]:
        if isinstance(error, SECClientError):
            summary = str(error)
        elif isinstance(error, SECFilingResolutionError):
            summary = str(error)
        elif isinstance(error, FundamentalIntegrityError):
            summary = "fundamental repository rejected the collection record"
        elif isinstance(error, FundamentalPersistenceError):
            summary = "fundamental repository persistence failed"
        elif isinstance(error, RawPayloadStoreError):
            summary = "raw payload storage or verification failed"
        else:
            summary = type(error).__name__
        return type(error).__name__, summary[:1000]

    def _combine_errors(
        self, errors: Iterable[Exception]
    ) -> tuple[str | None, str | None]:
        details = [self._safe_error(error) for error in errors]
        if not details:
            return None, None
        error_types = ", ".join(dict.fromkeys(item[0] for item in details))
        summary = "; ".join(item[1] for item in details)
        return error_types[:512], summary[:4000]

    def _now(self) -> datetime:
        value = self._clock()
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise SECCollectorError("collector clock must return a timezone-aware datetime")
        return value.astimezone(timezone.utc)

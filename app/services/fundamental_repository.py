"""Persistence for fundamental identities, observations, and run manifests.

This module does not collect provider data or calculate financial features.
All timestamps that assert upstream availability must be supplied by callers;
the repository only supplies created/recorded timestamps for this database.
"""

from __future__ import annotations

import re
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Iterable
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (
    AssetRecord,
    FeatureRunRecord,
    FeatureRunFundamentalInputRecord,
    FundamentalCollectionRunItemRecord,
    FundamentalCollectionRunRecord,
    FundamentalEntityAssetRecord,
    FundamentalEntityRecord,
    FundamentalObservationRecord,
    FundamentalPayloadObjectRecord,
    FundamentalPayloadManifestRecord,
    FundamentalCollectionAttemptRecord,
    FundamentalCollectionAttemptEventRecord,
    FundamentalCollectionRunPayloadRecord,
    FundamentalObservationPayloadRecord,
    FundamentalCollectionRunObservationRecord,
    FundamentalObservationLineageRecord,
)
from app.db.session import SessionLocal


class FundamentalIntegrityError(ValueError):
    """A requested fundamental record violates identity or history rules."""


class FundamentalPersistenceError(RuntimeError):
    """A fundamental database operation failed."""


@dataclass(frozen=True)
class CollectionAttemptEvent:
    event_type: str
    event_key: str
    occurred_at: datetime
    fundamental_entity_id: UUID | None
    attempt_number: int | None
    checkpoint: dict[str, Any] | None
    error_type: str | None
    error_summary: str | None
    collection_run_id: UUID | None
    payload_manifest_id: UUID | None


@dataclass(frozen=True)
class CollectionAttemptProgress:
    attempt_id: UUID
    started_at: datetime
    events: tuple[CollectionAttemptEvent, ...]


# Historical PIT timestamps are intentionally disabled until a versioned policy
# has been reviewed and explicitly added here.
APPROVED_PIT_POLICY_VERSIONS: frozenset[str] = frozenset()


def _aware_utc(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise FundamentalIntegrityError(f"{field} must be timezone-aware")
    return value.astimezone(timezone.utc)


def _nonempty(value: str, field: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise FundamentalIntegrityError(f"{field} must be a string")
    normalized = value.strip()
    if not normalized or len(normalized) > max_length:
        raise FundamentalIntegrityError(f"{field} must contain 1 to {max_length} characters")
    return normalized


def _run(session_factory, operation):
    session: Session | None = None
    try:
        session = session_factory()
        result = operation(session)
        session.commit()
        return result
    except FundamentalIntegrityError:
        if session is not None:
            session.rollback()
        raise
    except IntegrityError as exc:
        if session is not None:
            session.rollback()
        raise FundamentalIntegrityError(f"fundamental database constraint rejected the record: {exc.orig}") from exc
    except Exception as exc:
        if session is not None:
            session.rollback()
        raise FundamentalPersistenceError(f"fundamental database operation failed: {exc}") from exc
    finally:
        if session is not None:
            session.close()


def register_fundamental_entity(
    *,
    provider: str,
    provider_entity_id: str,
    entity_type: str,
    legal_name: str | None = None,
    created_at: datetime | None = None,
) -> UUID:
    """Register a provider-scoped issuer identity; this never creates an Asset."""
    provider = _nonempty(provider, "provider", 32).lower()
    provider_entity_id = _nonempty(provider_entity_id, "provider_entity_id", 64)
    if provider == "sec_edgar":
        if not re.fullmatch(r"[0-9]{1,10}", provider_entity_id):
            raise FundamentalIntegrityError("SEC CIK must contain one to ten digits")
        provider_entity_id = provider_entity_id.zfill(10)
    entity_type = _nonempty(entity_type, "entity_type", 24).upper()
    if entity_type not in {"ISSUER", "COMPANY", "FUND", "OTHER"}:
        raise FundamentalIntegrityError("entity_type must be ISSUER, COMPANY, FUND, or OTHER")
    now = _aware_utc(created_at or datetime.now(timezone.utc), "created_at")

    def operation(session: Session):
        record = FundamentalEntityRecord(
            id=uuid4(), provider=provider, provider_entity_id=provider_entity_id,
            entity_type=entity_type, legal_name=legal_name, created_at=now,
        )
        session.add(record)
        session.flush()
        return record.id

    return _run(SessionLocal, operation)


def _find_fundamental_entity(*, provider: str, provider_entity_id: str) -> tuple[UUID, str] | None:
    provider = _nonempty(provider, "provider", 32).lower()
    provider_entity_id = _nonempty(provider_entity_id, "provider_entity_id", 64)
    if provider == "sec_edgar":
        if not re.fullmatch(r"[0-9]{1,10}", provider_entity_id):
            raise FundamentalIntegrityError("SEC CIK must contain one to ten digits")
        provider_entity_id = provider_entity_id.zfill(10)

    def operation(session: Session):
        record = session.query(FundamentalEntityRecord).filter_by(
            provider=provider, provider_entity_id=provider_entity_id
        ).one_or_none()
        return None if record is None else (record.id, record.entity_type)

    return _run(SessionLocal, operation)


def get_fundamental_entity_id(*, provider: str, provider_entity_id: str) -> UUID | None:
    existing = _find_fundamental_entity(
        provider=provider, provider_entity_id=provider_entity_id
    )
    return None if existing is None else existing[0]


def get_or_register_fundamental_entity(
    *,
    provider: str,
    provider_entity_id: str,
    entity_type: str,
    legal_name: str | None = None,
) -> UUID:
    provider = _nonempty(provider, "provider", 32).lower()
    provider_entity_id = _nonempty(provider_entity_id, "provider_entity_id", 64)
    if provider == "sec_edgar":
        if not re.fullmatch(r"[0-9]{1,10}", provider_entity_id):
            raise FundamentalIntegrityError("SEC CIK must contain one to ten digits")
        provider_entity_id = provider_entity_id.zfill(10)
    entity_type = _nonempty(entity_type, "entity_type", 24).upper()
    if entity_type not in {"ISSUER", "COMPANY", "FUND", "OTHER"}:
        raise FundamentalIntegrityError("entity_type must be ISSUER, COMPANY, FUND, or OTHER")
    now = datetime.now(timezone.utc)

    def operation(session: Session):
        record = session.query(FundamentalEntityRecord).filter_by(
            provider=provider, provider_entity_id=provider_entity_id
        ).with_for_update().one_or_none()
        if record is not None:
            if record.entity_type != entity_type:
                raise FundamentalIntegrityError("existing provider identity has a different entity type")
            return record.id
        record = FundamentalEntityRecord(
            id=uuid4(), provider=provider, provider_entity_id=provider_entity_id,
            entity_type=entity_type, legal_name=legal_name, created_at=now,
        )
        session.add(record)
        session.flush()
        return record.id

    try:
        return _run(SessionLocal, operation)
    except FundamentalIntegrityError:
        existing = _find_fundamental_entity(
            provider=provider, provider_entity_id=provider_entity_id
        )
        if existing is None or existing[1] != entity_type:
            raise
        return existing[0]


def link_fundamental_entity_to_asset(
    *,
    fundamental_entity_id: UUID,
    asset_id: UUID,
    valid_from: datetime,
    mapping_source: str,
    mapping_quality: str,
    valid_to: datetime | None = None,
    recorded_at: datetime | None = None,
) -> None:
    """Record an explicitly evidenced issuer-to-security mapping."""
    start = _aware_utc(valid_from, "valid_from")
    end = None if valid_to is None else _aware_utc(valid_to, "valid_to")
    recorded = _aware_utc(recorded_at or datetime.now(timezone.utc), "recorded_at")
    source = _nonempty(mapping_source, "mapping_source", 128)
    quality = _nonempty(mapping_quality, "mapping_quality", 24).upper()
    if quality not in {"VERIFIED", "REVIEWED"}:
        raise FundamentalIntegrityError("mapping_quality must be VERIFIED or REVIEWED")
    if end is not None and end <= start:
        raise FundamentalIntegrityError("valid_to must be later than valid_from")

    def operation(session: Session):
        if session.get(FundamentalEntityRecord, fundamental_entity_id) is None:
            raise FundamentalIntegrityError(f"unknown fundamental_entity_id: {fundamental_entity_id}")
        if session.get(AssetRecord, asset_id) is None:
            raise FundamentalIntegrityError(f"unknown asset_id: {asset_id}")
        session.add(FundamentalEntityAssetRecord(
            fundamental_entity_id=fundamental_entity_id,
            asset_id=asset_id,
            valid_from=start,
            valid_to=end,
            recorded_at=recorded,
            mapping_source=source,
            mapping_quality=quality,
        ))

    _run(SessionLocal, operation)


def record_fundamental_collection_run(
    *,
    provider: str,
    started_at: datetime,
    completed_at: datetime,
    status: str,
    collector_version: str,
    scope: dict[str, Any],
    items: Iterable[dict[str, Any]],
    payload_hash: str | None = None,
    error_summary: str | None = None,
    created_at: datetime | None = None,
    attempt_id: UUID | None = None,
    payload_manifest_ids: Iterable[UUID] = (),
    terminal_checkpoint: dict[str, Any] | None = None,
) -> UUID:
    """Persist one completed collection run and all per-entity outcomes atomically."""
    provider = _nonempty(provider, "provider", 32).lower()
    version = _nonempty(collector_version, "collector_version", 64)
    start = _aware_utc(started_at, "started_at")
    completed = _aware_utc(completed_at, "completed_at")
    created = _aware_utc(created_at or datetime.now(timezone.utc), "created_at")
    status = _nonempty(status, "status", 16).upper()
    if not isinstance(scope, dict):
        raise FundamentalIntegrityError("scope must be an explicit object")
    if completed < start:
        raise FundamentalIntegrityError("completed_at cannot precede started_at")
    if status not in {"SUCCEEDED", "PARTIAL", "FAILED"}:
        raise FundamentalIntegrityError("status must be SUCCEEDED, PARTIAL, or FAILED")
    normalized_items: list[dict[str, Any]] = []
    for item in items:
        item_status = _nonempty(item["status"], "item.status", 16).upper()
        if item_status not in {"SUCCEEDED", "FAILED", "SKIPPED"}:
            raise FundamentalIntegrityError("collection item status is invalid")
        count = item["observation_count"]
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise FundamentalIntegrityError("observation_count must be a non-negative integer")
        normalized_items.append({
            "fundamental_entity_id": item["fundamental_entity_id"],
            "status": item_status,
            "observation_count": count,
            "error_detail": item.get("error_detail"),
            "attempted_at": _aware_utc(item["attempted_at"], "item.attempted_at"),
        })
    item_outcomes = {item["status"] for item in normalized_items}
    if status == "SUCCEEDED" and item_outcomes - {"SUCCEEDED"}:
        raise FundamentalIntegrityError("SUCCEEDED run cannot contain failed or skipped items")
    if status == "PARTIAL" and ("SUCCEEDED" not in item_outcomes or not item_outcomes.intersection({"FAILED", "SKIPPED"})):
        raise FundamentalIntegrityError("PARTIAL run requires both successful and unsuccessful items")
    if payload_hash is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", payload_hash):
        raise FundamentalIntegrityError("payload_hash must be a SHA-256 hex digest")
    manifests = list(dict.fromkeys(payload_manifest_ids))
    run_scope = dict(scope)
    if attempt_id is not None:
        existing_attempt_id = run_scope.get("attempt_id")
        if existing_attempt_id not in (None, str(attempt_id)):
            raise FundamentalIntegrityError("run scope attempt_id does not match the requested attempt")
        run_scope["attempt_id"] = str(attempt_id)
    run_id = uuid4()

    def operation(session: Session):
        attempt = None
        if attempt_id is not None:
            attempt = session.query(FundamentalCollectionAttemptRecord).filter_by(
                id=attempt_id
            ).with_for_update().one_or_none()
            if attempt is None or attempt.provider != provider:
                raise FundamentalIntegrityError("collection run attempt does not exist or has a different provider")
            terminal_event = session.query(FundamentalCollectionAttemptEventRecord).filter(
                FundamentalCollectionAttemptEventRecord.attempt_id == attempt_id,
                FundamentalCollectionAttemptEventRecord.event_type.in_(("COMPLETED", "FAILED", "CANCELLED")),
            ).one_or_none()
            if terminal_event is not None:
                raise FundamentalIntegrityError("collection attempt is already terminal")
        entity_ids = [item["fundamental_entity_id"] for item in normalized_items]
        if len(set(entity_ids)) != len(entity_ids):
            raise FundamentalIntegrityError("a collection run cannot contain duplicate entity items")
        for entity_id in entity_ids:
            entity = session.get(FundamentalEntityRecord, entity_id)
            if entity is None or entity.provider != provider:
                raise FundamentalIntegrityError("collection item entity must exist and match the run provider")
        for manifest_id in manifests:
            manifest = session.get(FundamentalPayloadManifestRecord, manifest_id)
            if manifest is None or manifest.provider != provider:
                raise FundamentalIntegrityError("collection run payload manifest is missing or has a different provider")
            if manifest.fundamental_entity_id is not None and manifest.fundamental_entity_id not in entity_ids:
                raise FundamentalIntegrityError("collection run payload manifest belongs to an unrelated entity")
        session.add(FundamentalCollectionRunRecord(
            id=run_id, provider=provider, started_at=start, completed_at=completed,
            scope=run_scope, status=status, collector_version=version,
            payload_hash=payload_hash, error_summary=error_summary, created_at=created,
        ))
        session.flush()
        session.add_all([
            FundamentalCollectionRunItemRecord(collection_run_id=run_id, **item)
            for item in normalized_items
        ])
        session.flush()
        session.add_all([
            FundamentalCollectionRunPayloadRecord(
                collection_run_id=run_id, payload_manifest_id=manifest_id, role="response"
            )
            for manifest_id in manifests
        ])
        session.flush()
        if attempt is not None:
            _append_attempt_event(
                session,
                attempt_id=attempt_id,
                event_key="collection-run-terminal",
                event_type="FAILED" if status == "FAILED" else "COMPLETED",
                occurred_at=completed,
                event_data={"status": status, "collection_run_id": run_id},
                error_summary=error_summary,
                checkpoint=terminal_checkpoint,
                collection_run_id=run_id,
                payload_manifest_id=manifests[0] if manifests else None,
            )
        return run_id

    return _run(SessionLocal, operation)


def save_fundamental_observation(
    *,
    fundamental_entity_id: UUID,
    provider: str,
    source_type: str,
    provider_dataset: str,
    provider_record_id: str,
    metric: str,
    source_metric: str,
    unit: str,
    period_type: str,
    available_at: datetime,
    pit_mode: str,
    timestamp_precision: str,
    normalization_version: str,
    quality: str,
    value_numeric: Decimal | int | float | None = None,
    value_text: str | None = None,
    asset_id: UUID | None = None,
    taxonomy: str | None = None,
    xbrl_concept: str | None = None,
    context_id: str | None = None,
    currency: str | None = None,
    fiscal_period_start: date | None = None,
    fiscal_period_end: date | None = None,
    form_type: str | None = None,
    accession_number: str | None = None,
    filed_at: date | None = None,
    accepted_at: datetime | None = None,
    published_at: datetime | None = None,
    pit_usable_at: datetime | None = None,
    pit_policy_version: str | None = None,
    availability_basis: str | None = None,
    revision: int = 1,
    supersedes_id: int | None = None,
    source_payload_uri: str | None = None,
    payload_hash: str | None = None,
    quality_reason: str | None = None,
    collection_run_id: UUID | None = None,
    created_at: datetime | None = None,
) -> int:
    """Insert one immutable source fact. Provider availability is never invented."""
    provider = _nonempty(provider, "provider", 32).lower()
    source_type = _nonempty(source_type, "source_type", 24).upper()
    if source_type not in {"COMPANY_FACTS", "FILING_XBRL", "SHARADAR"}:
        raise FundamentalIntegrityError("source_type is unsupported")
    dataset = _nonempty(provider_dataset, "provider_dataset", 64)
    record_id = _nonempty(provider_record_id, "provider_record_id", 256)
    metric = _nonempty(metric, "metric", 128)
    source_metric = _nonempty(source_metric, "source_metric", 256)
    unit = _nonempty(unit, "unit", 64)
    period_type = _nonempty(period_type, "period_type", 16).upper()
    pit_mode = _nonempty(pit_mode, "pit_mode", 16).upper()
    precision = _nonempty(timestamp_precision, "timestamp_precision", 16).upper()
    normalization_version = _nonempty(normalization_version, "normalization_version", 64)
    quality = _nonempty(quality, "quality", 24).upper()
    if revision < 1:
        raise FundamentalIntegrityError("revision must be positive")
    acquired = _aware_utc(available_at, "available_at")
    pit_time = None if pit_usable_at is None else _aware_utc(pit_usable_at, "pit_usable_at")
    accepted = None if accepted_at is None else _aware_utc(accepted_at, "accepted_at")
    published = None if published_at is None else _aware_utc(published_at, "published_at")
    created = _aware_utc(created_at or datetime.now(timezone.utc), "created_at")
    if pit_time is not None and pit_policy_version not in APPROVED_PIT_POLICY_VERSIONS:
        raise FundamentalIntegrityError("pit_usable_at requires an explicitly approved PIT policy version")
    if (value_numeric is None) == (value_text is None):
        raise FundamentalIntegrityError("exactly one of value_numeric and value_text must be supplied")
    if value_numeric is not None:
        try:
            numeric_value = Decimal(str(value_numeric))
        except Exception as exc:
            raise FundamentalIntegrityError("value_numeric must be a finite decimal") from exc
        if not numeric_value.is_finite():
            raise FundamentalIntegrityError("value_numeric must be a finite decimal")
    else:
        numeric_value = None
    if currency is not None:
        currency = _nonempty(currency, "currency", 3).upper()
        if len(currency) != 3:
            raise FundamentalIntegrityError("currency must be a three-letter code")
    if payload_hash is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", payload_hash):
        raise FundamentalIntegrityError("payload_hash must be a SHA-256 hex digest")
    if pit_policy_version is not None:
        pit_policy_version = _nonempty(pit_policy_version, "pit_policy_version", 64)
    if availability_basis is not None:
        availability_basis = _nonempty(availability_basis, "availability_basis", 64)

    def operation(session: Session):
        record = FundamentalObservationRecord(
            fundamental_entity_id=fundamental_entity_id, asset_id=asset_id,
            provider=provider, source_type=source_type, provider_dataset=dataset,
            provider_record_id=record_id, metric=metric, source_metric=source_metric,
            taxonomy=taxonomy, xbrl_concept=xbrl_concept, context_id=context_id,
            value_numeric=numeric_value, value_text=value_text, unit=unit, currency=currency,
            fiscal_period_start=fiscal_period_start, fiscal_period_end=fiscal_period_end,
            period_type=period_type, form_type=form_type, accession_number=accession_number,
            filed_at=filed_at, accepted_at=accepted, published_at=published,
            available_at=acquired, pit_usable_at=pit_time, pit_mode=pit_mode,
            pit_policy_version=pit_policy_version, timestamp_precision=precision,
            availability_basis=availability_basis, revision=revision,
            supersedes_id=supersedes_id, source_payload_uri=source_payload_uri,
            payload_hash=payload_hash, normalization_version=normalization_version,
            quality=quality, quality_reason=quality_reason,
            collection_run_id=collection_run_id, created_at=created,
        )
        session.add(record)
        session.flush()
        return record.id

    return _run(SessionLocal, operation)


def record_feature_run_fundamental_inputs(
    *,
    feature_run_id: UUID,
    observations: Iterable[tuple[int, int]],
) -> int:
    """Persist (observation_id, revision) inputs without changing price inputs."""
    rows = list(observations)
    if len({observation_id for observation_id, _ in rows}) != len(rows):
        raise FundamentalIntegrityError("duplicate observation IDs in a feature input manifest")
    if any(revision < 1 for _, revision in rows):
        raise FundamentalIntegrityError("input revisions must be positive")

    def operation(session: Session):
        if session.get(FeatureRunRecord, feature_run_id) is None:
            raise FundamentalIntegrityError(f"unknown feature_run_id: {feature_run_id}")
        session.add_all([
            FeatureRunFundamentalInputRecord(
                feature_run_id=feature_run_id,
                fundamental_observation_id=observation_id,
                revision=revision,
            )
            for observation_id, revision in rows
        ])
        session.flush()
        return len(rows)

    return _run(SessionLocal, operation)


def _canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")


def build_provider_record_id(*, cik: str, dataset: str, accession_number: str, taxonomy: str,
                             concept: str, unit: str, currency: str | None,
                             fiscal_period_start: date | None, fiscal_period_end: date | None,
                             context_signature: str) -> str:
    """Stable source-filing fact identity; accession separates individual filings."""
    if not re.fullmatch(r"\d{10}", cik):
        raise FundamentalIntegrityError("CIK must be a ten digit string")
    identity = {
        "cik": cik, "dataset": _nonempty(dataset, "dataset", 64),
        "accession": _nonempty(accession_number, "accession_number", 32),
        "taxonomy": _nonempty(taxonomy, "taxonomy", 128),
        "concept": _nonempty(concept, "concept", 256), "unit": _nonempty(unit, "unit", 64),
        "currency": currency, "period_start": fiscal_period_start,
        "period_end": fiscal_period_end, "context": _nonempty(context_signature, "context_signature", 512),
    }
    return hashlib.sha256(_canonical_json(identity)).hexdigest()


def build_logical_fact_id(*, cik: str, dataset: str, taxonomy: str, concept: str,
                          unit: str, currency: str | None, fiscal_period_start: date | None,
                          fiscal_period_end: date | None, context_signature: str,
                          identity_version: str = "v1") -> tuple[str, dict[str, Any]]:
    """Cross-filing identity. Do not use where context equivalence is uncertain."""
    if not re.fullmatch(r"\d{10}", cik):
        raise FundamentalIntegrityError("CIK must be a ten digit string")
    identity = {
        "identity_version": _nonempty(identity_version, "identity_version", 32),
        "cik": cik, "dataset": _nonempty(dataset, "dataset", 64),
        "taxonomy": _nonempty(taxonomy, "taxonomy", 128),
        "concept": _nonempty(concept, "concept", 256), "unit": _nonempty(unit, "unit", 64),
        "currency": currency, "period_start": fiscal_period_start,
        "period_end": fiscal_period_end, "context_signature": _nonempty(context_signature, "context_signature", 512),
    }
    return hashlib.sha256(_canonical_json(identity)).hexdigest(), identity


def record_payload_manifest(*, sha256: str, payload_uri: str, byte_length: int,
                            provider: str, dataset: str, original_filename: str,
                            request_identifier: str, retrieved_at: datetime,
                            fundamental_entity_id: UUID | None = None,
                            provider_entity_id: str | None = None, accession_number: str | None = None,
                            content_type: str | None = None, idempotency_key: str | None = None) -> UUID:
    """Record verified raw-object metadata; bytes remain in the external store."""
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise FundamentalIntegrityError("sha256 must be lowercase hexadecimal")
    provider = _nonempty(provider, "provider", 32).lower()
    dataset = _nonempty(dataset, "dataset", 64)
    filename = _nonempty(original_filename, "original_filename", 256)
    request_id = _nonempty(request_identifier, "request_identifier", 2048)
    if "?" in request_id or "#" in request_id or "://" in request_id or "@" in request_id:
        raise FundamentalIntegrityError("request_identifier must be a normalized path without URL credentials or query")
    if byte_length < 0:
        raise FundamentalIntegrityError("byte_length cannot be negative")
    retrieved = _aware_utc(retrieved_at, "retrieved_at")
    parsed_uri = urlparse(payload_uri)
    if parsed_uri.scheme != "file" or not parsed_uri.path:
        raise FundamentalIntegrityError("payload manifest requires a verifiable local file URI in this stage")
    local_path = Path(unquote(parsed_uri.path.lstrip("/")) if re.match(r"^/[A-Za-z]:", parsed_uri.path) else unquote(parsed_uri.path))
    if parsed_uri.netloc and parsed_uri.netloc not in {"", "localhost"}:
        local_path = Path(f"//{parsed_uri.netloc}{unquote(parsed_uri.path)}")
    try:
        actual = hashlib.sha256()
        actual_length = 0
        with local_path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                actual.update(chunk)
                actual_length += len(chunk)
    except OSError as exc:
        raise FundamentalPersistenceError(f"raw payload is not readable: {exc}") from exc
    if actual.hexdigest() != sha256 or actual_length != byte_length:
        raise FundamentalIntegrityError("raw payload URI does not match supplied hash and byte length")
    manifest_id = uuid4()

    def operation(session: Session):
        if fundamental_entity_id is not None and session.get(FundamentalEntityRecord, fundamental_entity_id) is None:
            raise FundamentalIntegrityError("unknown fundamental_entity_id")
        existing = session.query(FundamentalPayloadObjectRecord).filter_by(sha256=sha256).one_or_none()
        if existing is None:
            session.add(FundamentalPayloadObjectRecord(id=uuid4(), sha256=sha256, payload_uri=payload_uri,
                                                       byte_length=byte_length, created_at=datetime.now(timezone.utc)))
            session.flush()
            existing = session.query(FundamentalPayloadObjectRecord).filter_by(sha256=sha256).one()
        elif existing.payload_uri != payload_uri or existing.byte_length != byte_length:
            raise FundamentalIntegrityError("same payload hash was presented with different URI or byte length")
        if idempotency_key:
            prior = session.query(FundamentalPayloadManifestRecord).filter_by(
                provider=provider, dataset=dataset, idempotency_key=idempotency_key).one_or_none()
            if prior is not None:
                if prior.object_id != existing.id:
                    raise FundamentalIntegrityError("payload idempotency key was reused for different content")
                return prior.id
        session.add(FundamentalPayloadManifestRecord(
            id=manifest_id, object_id=existing.id, provider=provider, dataset=dataset,
            fundamental_entity_id=fundamental_entity_id, provider_entity_id=provider_entity_id,
            accession_number=accession_number, original_filename=filename, content_type=content_type,
            request_identifier=request_id, idempotency_key=idempotency_key,
            retrieved_at=retrieved, created_at=datetime.now(timezone.utc),
        ))
        session.flush()
        return manifest_id

    return _run(SessionLocal, operation)


def start_collection_attempt(*, provider: str, dataset: str, idempotency_key: str,
                             scope: dict[str, Any], collector_version: str,
                             started_at: datetime | None = None) -> UUID:
    provider = _nonempty(provider, "provider", 32).lower()
    dataset = _nonempty(dataset, "dataset", 64)
    key = _nonempty(idempotency_key, "idempotency_key", 128)
    version = _nonempty(collector_version, "collector_version", 64)
    if not isinstance(scope, dict):
        raise FundamentalIntegrityError("scope must be an object")
    scope_hash = hashlib.sha256(_canonical_json(scope)).hexdigest()
    timestamp = _aware_utc(started_at or datetime.now(timezone.utc), "started_at")

    def operation(session: Session):
        prior = session.query(FundamentalCollectionAttemptRecord).filter_by(
            provider=provider, dataset=dataset, idempotency_key=key).with_for_update().one_or_none()
        if prior is not None:
            if prior.scope_hash != scope_hash or prior.scope != scope:
                raise FundamentalIntegrityError("idempotency key was reused with a different scope")
            return prior.id
        attempt_id = uuid4()
        session.add(FundamentalCollectionAttemptRecord(
            id=attempt_id, provider=provider, dataset=dataset, idempotency_key=key,
            scope=scope, scope_hash=scope_hash, collector_version=version,
            started_at=timestamp, created_at=datetime.now(timezone.utc),
        ))
        session.flush()
        _append_attempt_event(session, attempt_id=attempt_id, event_key="start", event_type="STARTED",
                              occurred_at=timestamp, event_data={"scope_hash": scope_hash})
        return attempt_id

    return _run(SessionLocal, operation)


def _append_attempt_event(session: Session, *, attempt_id: UUID, event_key: str,
                          event_type: str, occurred_at: datetime, event_data: dict[str, Any],
                          fundamental_entity_id: UUID | None = None, attempt_number: int | None = None,
                          error_type: str | None = None, error_summary: str | None = None,
                          checkpoint: dict[str, Any] | None = None,
                          collection_run_id: UUID | None = None,
                          payload_manifest_id: UUID | None = None) -> UUID:
    event_type = _nonempty(event_type, "event_type", 32).upper()
    key = _nonempty(event_key, "event_key", 128)
    occurred = _aware_utc(occurred_at, "occurred_at")
    event_hash = hashlib.sha256(_canonical_json({
        "event_type": event_type, "entity": fundamental_entity_id,
        "attempt_number": attempt_number, "error_type": error_type,
        "error_summary": error_summary, "checkpoint": checkpoint,
        "collection_run_id": collection_run_id, "payload_manifest_id": payload_manifest_id,
        "event_data": event_data,
    })).hexdigest()
    prior = session.query(FundamentalCollectionAttemptEventRecord).filter_by(attempt_id=attempt_id, event_key=key).one_or_none()
    if prior is not None:
        if prior.event_hash != event_hash:
            raise FundamentalIntegrityError("attempt event idempotency key was reused with different content")
        return prior.id
    next_no = (session.query(FundamentalCollectionAttemptEventRecord.event_no)
               .filter_by(attempt_id=attempt_id).order_by(FundamentalCollectionAttemptEventRecord.event_no.desc()).with_for_update().first())
    event_id = uuid4()
    session.add(FundamentalCollectionAttemptEventRecord(
        id=event_id, attempt_id=attempt_id, event_key=key, event_no=(next_no[0] if next_no else 0) + 1,
        event_type=event_type, fundamental_entity_id=fundamental_entity_id, attempt_number=attempt_number,
        occurred_at=occurred, error_type=error_type, error_summary=error_summary,
        checkpoint=checkpoint, collection_run_id=collection_run_id,
        payload_manifest_id=payload_manifest_id, event_hash=event_hash,
    ))
    session.flush()
    return event_id


def append_collection_attempt_event(*, attempt_id: UUID, event_key: str, event_type: str,
                                   occurred_at: datetime | None = None,
                                   fundamental_entity_id: UUID | None = None,
                                   attempt_number: int | None = None, error_type: str | None = None,
                                   error_summary: str | None = None,
                                   checkpoint: dict[str, Any] | None = None,
                                   collection_run_id: UUID | None = None,
                                   payload_manifest_id: UUID | None = None) -> UUID:
    data = {"event_type": event_type, "entity": fundamental_entity_id, "attempt_number": attempt_number,
            "error_type": error_type, "error_summary": error_summary, "checkpoint": checkpoint,
            "collection_run_id": collection_run_id, "payload_manifest_id": payload_manifest_id}
    def operation(session: Session):
        if session.get(FundamentalCollectionAttemptRecord, attempt_id) is None:
            raise FundamentalIntegrityError("unknown collection attempt")
        return _append_attempt_event(session, attempt_id=attempt_id, event_key=event_key,
            event_type=event_type, occurred_at=occurred_at or datetime.now(timezone.utc), event_data=data,
            fundamental_entity_id=fundamental_entity_id, attempt_number=attempt_number,
            error_type=error_type, error_summary=error_summary, checkpoint=checkpoint,
            collection_run_id=collection_run_id, payload_manifest_id=payload_manifest_id)
    return _run(SessionLocal, operation)


def get_collection_attempt_progress(
    *, provider: str, dataset: str, idempotency_key: str
) -> CollectionAttemptProgress | None:
    provider = _nonempty(provider, "provider", 32).lower()
    dataset = _nonempty(dataset, "dataset", 64)
    key = _nonempty(idempotency_key, "idempotency_key", 128)

    def operation(session: Session):
        attempt = session.query(FundamentalCollectionAttemptRecord).filter_by(
            provider=provider, dataset=dataset, idempotency_key=key
        ).one_or_none()
        if attempt is None:
            return None
        rows = session.query(FundamentalCollectionAttemptEventRecord).filter_by(
            attempt_id=attempt.id
        ).order_by(FundamentalCollectionAttemptEventRecord.event_no).all()
        events = tuple(
            CollectionAttemptEvent(
                event_type=row.event_type,
                event_key=row.event_key,
                occurred_at=row.occurred_at,
                fundamental_entity_id=row.fundamental_entity_id,
                attempt_number=row.attempt_number,
                checkpoint=row.checkpoint,
                error_type=row.error_type,
                error_summary=row.error_summary,
                collection_run_id=row.collection_run_id,
                payload_manifest_id=row.payload_manifest_id,
            )
            for row in rows
        )
        return CollectionAttemptProgress(
            attempt_id=attempt.id,
            started_at=attempt.started_at,
            events=events,
        )

    return _run(SessionLocal, operation)


def persist_entity_collection_result(*, attempt_id: UUID, provider: str, fundamental_entity_id: UUID,
                                     started_at: datetime, completed_at: datetime, status: str,
                                     collector_version: str, observations: Iterable[FundamentalObservationRecord],
                                     payload_manifest_ids: Iterable[UUID] = (),
                                     logical_lineage: dict[str, dict[str, Any]] | None = None,
                                     error_summary: str | None = None) -> tuple[UUID, list[int]]:
    """Atomically store one entity's completed run, observations, links, and outcome event.

    Observation instances are prepared from actually acquired inputs by caller code;
    this operation never creates or substitutes provider data.
    """
    provider = _nonempty(provider, "provider", 32).lower()
    start = _aware_utc(started_at, "started_at")
    completed = _aware_utc(completed_at, "completed_at")
    status = _nonempty(status, "status", 16).upper()
    if completed < start or status not in {"SUCCEEDED", "FAILED", "SKIPPED"}:
        raise FundamentalIntegrityError("invalid entity result status or time range")
    rows = list(observations)
    manifests = list(payload_manifest_ids)
    if status != "SUCCEEDED" and rows:
        raise FundamentalIntegrityError("failed or skipped entity result cannot contain observations")
    if status == "SUCCEEDED" and any(row.provider != provider or row.fundamental_entity_id != fundamental_entity_id for row in rows):
        raise FundamentalIntegrityError("observations must match result provider and entity")
    source_keys = [(row.provider, row.provider_dataset, row.provider_record_id, row.revision) for row in rows]
    if len(source_keys) != len(set(source_keys)):
        raise FundamentalIntegrityError("entity result contains duplicate source observation identities")
    if status == "SUCCEEDED" and not rows:
        # Successful empty response is valid only if caller has real response evidence (manifest).
        if not manifests:
            raise FundamentalIntegrityError("successful empty result requires at least one acquired payload manifest")
    for row in rows:
        lineage = (logical_lineage or {}).get(row.provider_record_id)
        if lineage is None:
            continue
        identity_payload = lineage.get("identity_payload")
        logical_fact_id = lineage.get("logical_fact_id")
        if not isinstance(identity_payload, dict) or not isinstance(logical_fact_id, str):
            raise FundamentalIntegrityError("logical lineage requires an identity payload and hash")
        if hashlib.sha256(_canonical_json(identity_payload)).hexdigest() != logical_fact_id:
            raise FundamentalIntegrityError("logical_fact_id does not match its canonical identity payload")
        if identity_payload.get("dataset") != row.provider_dataset or identity_payload.get("taxonomy") != row.taxonomy or identity_payload.get("concept") != row.xbrl_concept or identity_payload.get("unit") != row.unit or identity_payload.get("currency") != row.currency:
            raise FundamentalIntegrityError("logical fact identity does not match source observation")
    run_id = uuid4()
    event_kind = {"SUCCEEDED": "ENTITY_SUCCEEDED", "FAILED": "ENTITY_FAILED", "SKIPPED": "ENTITY_SKIPPED"}[status]

    def operation(session: Session):
        attempt = session.get(FundamentalCollectionAttemptRecord, attempt_id)
        entity = session.get(FundamentalEntityRecord, fundamental_entity_id)
        if attempt is None or entity is None or attempt.provider != provider or entity.provider != provider:
            raise FundamentalIntegrityError("attempt, entity, and provider must match")
        for row in rows:
            lineage = (logical_lineage or {}).get(row.provider_record_id)
            if lineage is not None and lineage["identity_payload"].get("cik") != entity.provider_entity_id:
                raise FundamentalIntegrityError("logical fact identity CIK does not match its issuer entity")
        if any(session.get(FundamentalPayloadManifestRecord, manifest_id) is None for manifest_id in manifests):
            raise FundamentalIntegrityError("unknown payload manifest")
        for manifest_id in manifests:
            manifest = session.get(FundamentalPayloadManifestRecord, manifest_id)
            if manifest.provider != provider or (manifest.fundamental_entity_id not in (None, fundamental_entity_id)):
                raise FundamentalIntegrityError("payload manifest provider or entity does not match result")
        latest_event = session.query(FundamentalCollectionAttemptEventRecord).filter_by(
            attempt_id=attempt_id, fundamental_entity_id=fundamental_entity_id).order_by(
                FundamentalCollectionAttemptEventRecord.event_no.desc()).first()
        if latest_event is None or latest_event.attempt_number is None:
            raise FundamentalIntegrityError("entity result requires a numbered entity attempt event")
        entity_attempt_number = latest_event.attempt_number
        result_event_key = f"{fundamental_entity_id}:{entity_attempt_number}:{completed.isoformat()}:{status}"
        prior_result = session.query(FundamentalCollectionAttemptEventRecord).filter_by(
            attempt_id=attempt_id, event_key=result_event_key).one_or_none()
        if prior_result is not None:
            if prior_result.event_type != event_kind or prior_result.collection_run_id is None:
                raise FundamentalIntegrityError("idempotent entity outcome key conflicts with prior event")
            prior_observation_ids = list(session.scalars(select(FundamentalCollectionRunObservationRecord.observation_id)
                .where(FundamentalCollectionRunObservationRecord.collection_run_id == prior_result.collection_run_id)
                .order_by(FundamentalCollectionRunObservationRecord.observation_id)))
            return prior_result.collection_run_id, prior_observation_ids
        if latest_event.event_type not in {"ENTITY_STARTED", "ENTITY_RETRY"}:
            raise FundamentalIntegrityError("entity result requires an active entity attempt event")
        run_status = "SUCCEEDED" if status == "SUCCEEDED" else "FAILED"
        session.add(FundamentalCollectionRunRecord(
            id=run_id, provider=provider, started_at=start, completed_at=completed,
            scope={"attempt_id": str(attempt_id), "entity_id": str(fundamental_entity_id)},
            status=run_status, collector_version=collector_version,
            payload_hash=None, error_summary=error_summary, created_at=datetime.now(timezone.utc),
        ))
        session.flush()
        session.add(FundamentalCollectionRunItemRecord(
            collection_run_id=run_id, fundamental_entity_id=fundamental_entity_id,
            status=status, observation_count=len(rows), error_detail=error_summary,
            attempted_at=completed,
        ))
        session.flush()
        observation_ids: list[int] = []
        for source in rows:
            existing = session.query(FundamentalObservationRecord).filter_by(
                provider=source.provider, provider_dataset=source.provider_dataset,
                provider_record_id=source.provider_record_id, revision=source.revision).one_or_none()
            if existing is not None:
                comparable = ("fundamental_entity_id", "asset_id", "source_type", "metric", "source_metric", "taxonomy", "xbrl_concept", "context_id", "value_numeric", "value_text", "unit", "currency", "fiscal_period_start", "fiscal_period_end", "period_type", "form_type", "accession_number", "filed_at", "accepted_at", "published_at", "pit_usable_at", "pit_mode", "pit_policy_version", "timestamp_precision", "availability_basis", "supersedes_id", "source_payload_uri", "payload_hash", "normalization_version", "quality", "quality_reason")
                if any(getattr(existing, field) != getattr(source, field) for field in comparable):
                    raise FundamentalIntegrityError("provider record identity conflicts with existing immutable observation")
                observation_id = existing.id
            else:
                source.collection_run_id = run_id
                source.created_at = datetime.now(timezone.utc)
                session.add(source)
                session.flush()
                observation_id = source.id
            observation_ids.append(observation_id)
            session.add(FundamentalCollectionRunObservationRecord(collection_run_id=run_id, observation_id=observation_id))
            for manifest_id in manifests:
                session.add(FundamentalObservationPayloadRecord(observation_id=observation_id, payload_manifest_id=manifest_id, role="source"))
            lineage = (logical_lineage or {}).get(source.provider_record_id)
            if lineage is not None:
                prior_lineage = session.get(FundamentalObservationLineageRecord, observation_id)
                if prior_lineage is None:
                    session.add(FundamentalObservationLineageRecord(observation_id=observation_id, **lineage))
                elif (prior_lineage.logical_fact_id != lineage["logical_fact_id"] or
                      prior_lineage.logical_revision != lineage.get("logical_revision") or
                      prior_lineage.identity_version != lineage["identity_version"] or
                      prior_lineage.identity_payload != lineage["identity_payload"] or
                      prior_lineage.supersedes_observation_id != lineage.get("supersedes_observation_id")):
                    raise FundamentalIntegrityError("immutable observation has conflicting logical lineage")
        for manifest_id in manifests:
            session.add(FundamentalCollectionRunPayloadRecord(collection_run_id=run_id, payload_manifest_id=manifest_id, role="response"))
        session.flush()
        _append_attempt_event(session, attempt_id=attempt_id, event_key=result_event_key,
            event_type=event_kind, occurred_at=completed, event_data={"status": status, "observation_ids": observation_ids},
            fundamental_entity_id=fundamental_entity_id, attempt_number=entity_attempt_number,
            error_summary=error_summary, collection_run_id=run_id,
            payload_manifest_id=(manifests[0] if manifests else None))
        return run_id, observation_ids

    return _run(SessionLocal, operation)

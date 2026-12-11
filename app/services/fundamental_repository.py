"""Persistence for fundamental identities, observations, and run manifests.

This module does not collect provider data or calculate financial features.
All timestamps that assert upstream availability must be supplied by callers;
the repository only supplies created/recorded timestamps for this database.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Iterable
from uuid import UUID, uuid4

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
)
from app.db.session import SessionLocal


class FundamentalIntegrityError(ValueError):
    """A requested fundamental record violates identity or history rules."""


class FundamentalPersistenceError(RuntimeError):
    """A fundamental database operation failed."""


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
    run_id = uuid4()

    def operation(session: Session):
        entity_ids = [item["fundamental_entity_id"] for item in normalized_items]
        if len(set(entity_ids)) != len(entity_ids):
            raise FundamentalIntegrityError("a collection run cannot contain duplicate entity items")
        for entity_id in entity_ids:
            entity = session.get(FundamentalEntityRecord, entity_id)
            if entity is None or entity.provider != provider:
                raise FundamentalIntegrityError("collection item entity must exist and match the run provider")
        session.add(FundamentalCollectionRunRecord(
            id=run_id, provider=provider, started_at=start, completed_at=completed,
            scope=scope, status=status, collector_version=version,
            payload_hash=payload_hash, error_summary=error_summary, created_at=created,
        ))
        session.flush()
        session.add_all([
            FundamentalCollectionRunItemRecord(collection_run_id=run_id, **item)
            for item in normalized_items
        ])
        session.flush()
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

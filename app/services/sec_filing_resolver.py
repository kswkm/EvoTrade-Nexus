"""Exact CIK/ticker resolution and non-normalizing filing metadata extraction."""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from typing import Any, Mapping, Sequence

from app.services.sec_collection_policy import (
    SUPPORTED_FORM_TYPES,
    SECCollectionPolicyError,
    normalize_cik,
    normalize_company_name,
    normalize_form_type,
    normalize_ticker,
)


_ACCESSION_RE = re.compile(r"^[0-9]{10}-[0-9]{2}-[0-9]{6}$")


class SECFilingResolutionError(ValueError):
    """SEC ticker or filing metadata cannot be resolved without guessing."""


@dataclass(frozen=True)
class SECTickerCandidate:
    cik: str
    ticker: str
    title: str


@dataclass(frozen=True)
class SECFilingMetadata:
    accession_number: str
    form_type: str
    filed_at: date
    report_date: date | None
    accepted_at: datetime | None
    published_at: None
    available_at: datetime
    pit_usable_at: None
    primary_document: str | None
    raw_metadata: dict[str, Any]
    source_files: tuple[str, ...]


def resolve_ticker_candidates(
    payload: Mapping[str, Any],
    ticker: str,
    *,
    expected_company_name: str | None = None,
) -> tuple[SECTickerCandidate, ...]:
    try:
        wanted_ticker = normalize_ticker(ticker)
        wanted_name = (
            None
            if expected_company_name is None
            else normalize_company_name(expected_company_name)
        )
    except SECCollectionPolicyError as exc:
        raise SECFilingResolutionError(str(exc)) from exc

    candidates: list[SECTickerCandidate] = []
    by_cik: dict[str, SECTickerCandidate] = {}
    for row in payload.values():
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("ticker"), str)
            or not isinstance(row.get("title"), str)
            or isinstance(row.get("cik_str"), bool)
            or not isinstance(row.get("cik_str"), int)
        ):
            raise SECFilingResolutionError("ticker mapping contains a malformed entry")
        row_ticker = row["ticker"].strip().upper()
        if row_ticker != wanted_ticker:
            continue
        try:
            cik = normalize_cik(row["cik_str"])
        except SECCollectionPolicyError as exc:
            raise SECFilingResolutionError("matching ticker has an invalid CIK") from exc
        title = row["title"].strip()
        if not title:
            raise SECFilingResolutionError("matching ticker has an empty company name")
        if wanted_name is not None and normalize_company_name(title) != wanted_name:
            continue
        candidate = SECTickerCandidate(cik=cik, ticker=wanted_ticker, title=title)
        previous = by_cik.get(cik)
        if previous is not None:
            if previous.title != candidate.title:
                raise SECFilingResolutionError(
                    "ticker mapping contains conflicting names for the same CIK"
                )
            continue
        by_cik[cik] = candidate
        candidates.append(candidate)
    return tuple(candidates)


def additional_submissions_filenames(payload: Mapping[str, Any]) -> tuple[str, ...]:
    filings = payload.get("filings")
    if not isinstance(filings, dict):
        raise SECFilingResolutionError("submissions response has no filings object")
    files = filings.get("files", [])
    if not isinstance(files, list):
        raise SECFilingResolutionError("submissions files field must be a list")
    names: list[str] = []
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            raise SECFilingResolutionError("submissions files contains a malformed entry")
        name = item["name"]
        if name not in names:
            names.append(name)
    return tuple(names)


def resolve_allowed_filings(
    submissions: Mapping[str, Any],
    *,
    expected_cik: str,
    submissions_received_at: datetime,
    additional_payloads: Sequence[tuple[str, Mapping[str, Any], datetime]] = (),
) -> tuple[SECFilingMetadata, ...]:
    try:
        normalized_cik = normalize_cik(expected_cik)
    except SECCollectionPolicyError as exc:
        raise SECFilingResolutionError("expected issuer CIK is invalid") from exc
    filings = submissions.get("filings")
    if not isinstance(filings, dict):
        raise SECFilingResolutionError("submissions response has no filings object")
    rows = _column_rows(filings.get("recent"), "recent submissions")
    sources: list[tuple[str, Sequence[dict[str, Any]], datetime]] = [
        ("submissions", rows, submissions_received_at)
    ]
    for filename, payload, received_at in additional_payloads:
        sources.append((filename, _column_rows(payload, filename), received_at))

    resolved: dict[str, SECFilingMetadata] = {}
    for source_name, source_rows, received_at in sources:
        if received_at.tzinfo is None or received_at.utcoffset() is None:
            raise SECFilingResolutionError("payload receipt time must be timezone-aware")
        available_at = received_at.astimezone(timezone.utc)
        for row in source_rows:
            form = normalize_form_type(row["form"])
            if form not in SUPPORTED_FORM_TYPES:
                continue
            accession = row["accessionNumber"]
            if not isinstance(accession, str) or not _ACCESSION_RE.fullmatch(accession):
                raise SECFilingResolutionError("filing accession number is malformed")
            if accession[:10] != normalized_cik:
                raise SECFilingResolutionError(
                    "filing accession CIK does not match the requested issuer"
                )
            filed_at = _parse_date(row["filingDate"], required=True, field="filingDate")
            report_date = _parse_date(row.get("reportDate"), required=False, field="reportDate")
            accepted_at = _parse_accepted_at(row.get("acceptanceDateTime"))
            primary_document = row.get("primaryDocument")
            if primary_document is not None and not isinstance(primary_document, str):
                raise SECFilingResolutionError("primaryDocument must be a string when present")
            metadata = SECFilingMetadata(
                accession_number=accession,
                form_type=form,
                filed_at=filed_at,
                report_date=report_date,
                accepted_at=accepted_at,
                published_at=None,
                available_at=available_at,
                pit_usable_at=None,
                primary_document=primary_document,
                raw_metadata=dict(row),
                source_files=(source_name,),
            )
            prior = resolved.get(accession)
            if prior is None:
                resolved[accession] = metadata
                continue
            if (
                prior.form_type != metadata.form_type
                or prior.filed_at != metadata.filed_at
                or prior.report_date != metadata.report_date
                or prior.primary_document != metadata.primary_document
            ):
                raise SECFilingResolutionError(
                    "duplicate accession has conflicting filing metadata"
                )
            resolved[accession] = replace(
                prior,
                source_files=prior.source_files + (source_name,),
            )
    return tuple(
        sorted(
            resolved.values(),
            key=lambda item: (item.filed_at, item.accession_number),
            reverse=True,
        )
    )


def _column_rows(columns: Any, source: str) -> tuple[dict[str, Any], ...]:
    if columns is None and source == "recent submissions":
        return ()
    if not isinstance(columns, dict):
        raise SECFilingResolutionError(f"{source} filing columns must be an object")
    required = ("accessionNumber", "form", "filingDate")
    if any(not isinstance(columns.get(name), list) for name in required):
        raise SECFilingResolutionError(f"{source} is missing required filing columns")
    lengths = {len(columns[name]) for name in required}
    if len(lengths) != 1:
        raise SECFilingResolutionError(f"{source} filing columns have inconsistent lengths")
    row_count = next(iter(lengths))
    result: list[dict[str, Any]] = []
    for index in range(row_count):
        row = {
            name: values[index]
            for name, values in columns.items()
            if isinstance(values, list) and index < len(values)
        }
        result.append(row)
    return tuple(result)


def _parse_date(value: Any, *, required: bool, field: str) -> date | None:
    if value in (None, "") and not required:
        return None
    if not isinstance(value, str):
        raise SECFilingResolutionError(f"{field} must be an ISO date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise SECFilingResolutionError(f"{field} must be an ISO date") from exc


def _parse_accepted_at(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if not isinstance(value, str):
        raise SECFilingResolutionError("acceptanceDateTime must be a string when present")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise SECFilingResolutionError("acceptanceDateTime is malformed") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)

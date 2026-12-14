"""Strict validation for SEC endpoint payloads; no response is fabricated."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class SECResponseKind(StrEnum):
    VALID = "VALID"
    EMPTY = "EMPTY"
    MALFORMED = "MALFORMED"
    UNEXPECTED = "UNEXPECTED"
    OVERSIZED = "OVERSIZED"
    IDENTITY_MISMATCH = "IDENTITY_MISMATCH"


class SECClientError(RuntimeError):
    """Base for SEC client failures."""


class SECResponseValidationError(SECClientError):
    def __init__(self, message: str, kind: SECResponseKind):
        super().__init__(message)
        self.kind = kind


class SECResponseTooLargeError(SECResponseValidationError):
    def __init__(self, message: str = "SEC response exceeds configured size limit"):
        super().__init__(message, SECResponseKind.OVERSIZED)


class SECRequestKind(StrEnum):
    COMPANY_TICKERS = "COMPANY_TICKERS"
    SUBMISSIONS = "SUBMISSIONS"
    ADDITIONAL_SUBMISSIONS = "ADDITIONAL_SUBMISSIONS"
    COMPANY_FACTS = "COMPANY_FACTS"
    FILING_DOCUMENT = "FILING_DOCUMENT"


@dataclass(frozen=True)
class ValidatedSECBody:
    body: bytes
    json_data: dict[str, Any] | None


class SECResponseValidator:
    JSON_CONTENT_TYPES = {"application/json", "text/json"}

    @classmethod
    def validate(cls, *, status_code: int, content_type: str | None, body: bytes,
                 request_kind: SECRequestKind, max_response_bytes: int,
                 expected_cik: str | None = None,
                 expected_accession: str | None = None,
                 content_encoding: str | None = None) -> ValidatedSECBody:
        if status_code != 200:
            raise SECResponseValidationError("SEC response status is not successful", SECResponseKind.UNEXPECTED)
        if len(body) > max_response_bytes:
            raise SECResponseTooLargeError()
        if not body or not body.strip():
            raise SECResponseValidationError("SEC returned an empty response body", SECResponseKind.EMPTY)
        if content_encoding and content_encoding.strip().lower() not in {"identity"}:
            raise SECResponseValidationError(
                "SEC response used an unsupported content encoding",
                SECResponseKind.UNEXPECTED,
            )
        normalized_content_type = (content_type or "").split(";", 1)[0].strip().lower()
        if request_kind is SECRequestKind.FILING_DOCUMENT:
            allowed = normalized_content_type in {
                "application/xml", "text/xml", "text/plain", "text/html", "application/octet-stream",
            } or normalized_content_type.endswith("+xml")
            if not allowed:
                raise SECResponseValidationError("SEC filing response has an unexpected content type", SECResponseKind.UNEXPECTED)
            return ValidatedSECBody(body=body, json_data=None)
        if normalized_content_type not in cls.JSON_CONTENT_TYPES and not re.fullmatch(r"application/[a-z0-9.+-]+\+json", normalized_content_type):
            raise SECResponseValidationError("SEC JSON endpoint returned an unexpected content type", SECResponseKind.UNEXPECTED)
        try:
            decoded = json.loads(body)
        except (json.JSONDecodeError, UnicodeDecodeError, TypeError) as exc:
            raise SECResponseValidationError("SEC response is not valid JSON", SECResponseKind.MALFORMED) from exc
        if not isinstance(decoded, dict):
            raise SECResponseValidationError("SEC JSON top-level value must be an object", SECResponseKind.UNEXPECTED)
        if not decoded:
            raise SECResponseValidationError("SEC returned an empty JSON object", SECResponseKind.EMPTY)
        cls._validate_shape(decoded, request_kind)
        if expected_cik is not None:
            actual = decoded.get("cik")
            if actual is None or str(actual).zfill(10) != expected_cik.zfill(10):
                raise SECResponseValidationError("SEC response CIK does not match request", SECResponseKind.IDENTITY_MISMATCH)
        if expected_accession is not None:
            if not cls._contains_accession(decoded, expected_accession):
                raise SECResponseValidationError("SEC response does not contain the requested accession", SECResponseKind.IDENTITY_MISMATCH)
        return ValidatedSECBody(body=body, json_data=decoded)

    @classmethod
    def _validate_shape(cls, payload: dict[str, Any], kind: SECRequestKind) -> None:
        if kind is SECRequestKind.COMPANY_TICKERS:
            # The SEC ticker file is an object keyed by row number. Validate entries
            # without requiring future/optional metadata fields.
            entries = list(payload.values())
            if not entries:
                raise SECResponseValidationError("SEC ticker response contains no entries", SECResponseKind.EMPTY)
            for entry in entries:
                if not isinstance(entry, dict) or not isinstance(entry.get("cik_str"), int) or not isinstance(entry.get("ticker"), str) or not isinstance(entry.get("title"), str):
                    raise SECResponseValidationError("SEC ticker response has an unexpected structure", SECResponseKind.UNEXPECTED)
        elif kind is SECRequestKind.SUBMISSIONS:
            if not payload.get("cik") or not isinstance(payload.get("name"), str) or not isinstance(payload.get("filings"), dict):
                raise SECResponseValidationError("SEC submissions response is missing required issuer fields", SECResponseKind.UNEXPECTED)
        elif kind is SECRequestKind.ADDITIONAL_SUBMISSIONS:
            columns = ("accessionNumber", "form", "filingDate")
            values = [payload.get(column) for column in columns]
            if any(not isinstance(value, list) for value in values):
                raise SECResponseValidationError(
                    "SEC additional submissions response is missing required filing columns",
                    SECResponseKind.UNEXPECTED,
                )
            lengths = {len(value) for value in values}
            if len(lengths) != 1:
                raise SECResponseValidationError(
                    "SEC additional submissions filing columns have inconsistent lengths",
                    SECResponseKind.UNEXPECTED,
                )
            if not lengths or not next(iter(lengths)):
                raise SECResponseValidationError(
                    "SEC additional submissions response contains no filings",
                    SECResponseKind.EMPTY,
                )
            accessions, forms, filing_dates = values
            if any(
                not isinstance(accession, str)
                or not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", accession)
                for accession in accessions
            ) or any(not isinstance(form, str) or not form for form in forms) or any(
                not isinstance(filing_date, str) or not filing_date for filing_date in filing_dates
            ):
                raise SECResponseValidationError(
                    "SEC additional submissions response contains invalid filing rows",
                    SECResponseKind.UNEXPECTED,
                )
        elif kind is SECRequestKind.COMPANY_FACTS:
            if not payload.get("cik") or not isinstance(payload.get("facts"), dict):
                raise SECResponseValidationError("SEC Company Facts response is missing required issuer fields", SECResponseKind.UNEXPECTED)

    @classmethod
    def _contains_accession(cls, payload: dict[str, Any], accession: str) -> bool:
        filings = payload.get("filings")
        if isinstance(filings, dict):
            recent = filings.get("recent")
            if isinstance(recent, dict) and isinstance(recent.get("accessionNumber"), list):
                return accession in recent["accessionNumber"]
            historical = filings.get("files")
            if isinstance(historical, list) and any(
                isinstance(item, dict) and item.get("accessionNumber") == accession
                for item in historical
            ):
                return True
        facts = payload.get("facts")
        if isinstance(facts, dict):
            for taxonomy in facts.values():
                if not isinstance(taxonomy, dict):
                    continue
                for concept in taxonomy.values():
                    if not isinstance(concept, dict):
                        continue
                    units = concept.get("units")
                    if not isinstance(units, dict):
                        continue
                    for observations in units.values():
                        if isinstance(observations, list) and any(
                            isinstance(item, dict) and item.get("accn") == accession
                            for item in observations
                        ):
                            return True
        return False

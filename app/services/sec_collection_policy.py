"""Stable, deliberately narrow SEC collection rules."""
from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable


SEC_PROVIDER = "sec_edgar"
SEC_DATASET = "sec_fundamentals"
SEC_COLLECTOR_VERSION = "sec-fundamental-collector/1"
MAX_ENTITY_ATTEMPTS = 3
SUPPORTED_FORM_TYPES = frozenset({"10-K", "10-Q", "10-K/A", "10-Q/A"})

_CIK_RE = re.compile(r"^[0-9]{1,10}$")
_TICKER_RE = re.compile(r"^[A-Z0-9][A-Z0-9.-]{0,14}$")


class SECCollectionPolicyError(ValueError):
    """Input does not conform to the initial SEC collection policy."""


def normalize_cik(value: str | int) -> str:
    if isinstance(value, bool):
        raise SECCollectionPolicyError("CIK must contain one to ten digits")
    cik = str(value).strip()
    if not _CIK_RE.fullmatch(cik) or int(cik) == 0:
        raise SECCollectionPolicyError("CIK must contain one to ten non-zero digits")
    return cik.zfill(10)


def normalize_cik_allowlist(
    values: str | Iterable[str | int],
) -> frozenset[str]:
    if isinstance(values, str):
        if not values.strip():
            return frozenset()
        entries: Iterable[str | int] = values.split(",")
    else:
        entries = values

    normalized: set[str] = set()
    try:
        for value in entries:
            if isinstance(value, str) and not value.strip():
                raise SECCollectionPolicyError("CIK allowlist contains an empty entry")
            normalized.add(normalize_cik(value))
    except TypeError as exc:
        raise SECCollectionPolicyError("CIK allowlist must be a sequence of CIKs") from exc
    return frozenset(normalized)


def normalize_ticker(value: str) -> str:
    if not isinstance(value, str):
        raise SECCollectionPolicyError("ticker must be a string")
    ticker = value.strip().upper()
    if not _TICKER_RE.fullmatch(ticker):
        raise SECCollectionPolicyError("ticker has an invalid format")
    return ticker


def normalize_company_name(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SECCollectionPolicyError("company name must not be empty")
    return " ".join(value.casefold().split())


def normalize_form_type(value: str) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip().upper()


def payload_idempotency_key(*, dataset: str, request_identifier: str, sha256: str) -> str:
    identity = f"{SEC_PROVIDER}\0{dataset}\0{request_identifier}\0{sha256}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()

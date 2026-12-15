"""Fail-closed, typed HTTP access to SEC EDGAR endpoints.

This client is synchronous and GET-only. It returns the original response body
bytes and metadata; payload persistence and database writes belong elsewhere.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Callable
from urllib.parse import urlsplit, unquote

import httpx

from app.core.config import Settings, get_settings
from app.services.sec_rate_limiter import SEC_RATE_LIMITER, SECRateLimiter
from app.services.sec_response_validator import (
    SECClientError,
    SECRequestKind,
    SECResponseTooLargeError,
    SECResponseValidationError,
    SECResponseValidator,
)


class SECConfigurationError(SECClientError):
    """SEC client settings are missing or unsafe."""


class SECRequestError(SECClientError):
    """Request failed or returned a permanent/unexpected HTTP status."""


class SECRateLimitError(SECRequestError):
    """SEC returned HTTP 429 after the bounded retry policy."""


class SECForbiddenError(SECRequestError):
    """SEC denied the request; this is never retried automatically."""


class SECNotFoundError(SECRequestError):
    """Requested SEC resource does not exist."""


class SECTimeoutError(SECRequestError):
    """Request timed out after the bounded retry policy."""


class SECRetryAfterTooLongError(SECRequestError):
    """SEC requested a delay beyond the configured automatic retry window."""


@dataclass(frozen=True)
class SECResponse:
    status_code: int
    content_type: str | None
    response_size: int
    sha256: str
    request_url: str
    received_at: datetime
    body: bytes
    json_data: dict | None


_USER_AGENT_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}/[A-Za-z0-9][A-Za-z0-9._+-]{0,31} "
    r"\([A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\)$"
)
_CIK_RE = re.compile(r"^[0-9]{1,10}$")
_ACCESSION_RE = re.compile(r"^[0-9]{10}-[0-9]{2}-[0-9]{6}$")
_ADDITIONAL_SUBMISSIONS_RE = re.compile(r"^CIK[0-9]{10}-submissions-[0-9]{3,}\.json$")
_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,254}$")


def validate_sec_url(url: str) -> str:
    """Accept only exact SEC HTTPS hosts and endpoint path shapes used here."""
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        port = parsed.port
    except (ValueError, AttributeError) as exc:
        raise SECRequestError("SEC URL is malformed") from exc
    if parsed.scheme != "https" or host not in {"www.sec.gov", "data.sec.gov"}:
        raise SECRequestError("only HTTPS requests to www.sec.gov or data.sec.gov are allowed")
    if port not in (None, 443) or parsed.username is not None or parsed.password is not None:
        raise SECRequestError("SEC URL contains an unapproved port or user information")
    if parsed.query or parsed.fragment or unquote(parsed.path) != parsed.path:
        raise SECRequestError("SEC URL query, fragment, and encoded path components are not allowed")
    allowed = (
        host == "www.sec.gov" and parsed.path == "/files/company_tickers.json"
    ) or (
        host == "data.sec.gov" and bool(re.fullmatch(r"/submissions/CIK[0-9]{10}\.json", parsed.path))
    ) or (
        host == "data.sec.gov" and bool(re.fullmatch(r"/api/xbrl/companyfacts/CIK[0-9]{10}\.json", parsed.path))
    ) or (
        host == "data.sec.gov" and bool(re.fullmatch(
            r"/submissions/CIK[0-9]{10}-submissions-[0-9]{3,}\.json",
            parsed.path,
        ))
    ) or (
        host == "www.sec.gov" and bool(re.fullmatch(r"/Archives/edgar/data/[0-9]{1,10}/[0-9]{18}/[A-Za-z0-9][A-Za-z0-9_.-]{0,254}", parsed.path))
        and not any(part in {".", ".."} for part in parsed.path.split("/"))
    )
    if not allowed:
        raise SECRequestError("SEC URL is outside the client's typed endpoint allowlist")
    return url


def _normalize_cik(cik: str | int) -> str:
    value = str(cik)
    if not _CIK_RE.fullmatch(value):
        raise SECRequestError("CIK must contain one to ten digits")
    return value.zfill(10)


def _validate_user_agent(value: str) -> str:
    normalized = value.strip() if isinstance(value, str) else ""
    if not _USER_AGENT_RE.fullmatch(normalized):
        raise SECConfigurationError(
            "SEC_USER_AGENT must contain a product/version and a contact email in parentheses"
        )
    contact = normalized.rsplit("(", 1)[1][:-1]
    local, domain = contact.rsplit("@", 1)
    labels = domain.split(".")
    if local.startswith(".") or local.endswith(".") or ".." in local or any(
        not label
        or len(label) > 63
        or label.startswith("-")
        or label.endswith("-")
        for label in labels
    ) or not re.fullmatch(r"[A-Za-z]{2,}", labels[-1]):
        raise SECConfigurationError(
            "SEC_USER_AGENT must contain a product/version and a contact email in parentheses"
        )
    return normalized


class SECEDGARClient:
    def __init__(self, *, settings: Settings | None = None,
                 transport: httpx.BaseTransport | None = None,
                 rate_limiter: SECRateLimiter | None = None,
                 sleeper: Callable[[float], None] = time.sleep,
                 random_value: Callable[[], float] = random.random,
                 now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        self.settings = settings or get_settings()
        self.user_agent = _validate_user_agent(self.settings.sec_user_agent)
        if self.settings.app_env == "production":
            contact_domain = self.user_agent.rsplit("@", 1)[1][:-1].casefold()
            if contact_domain == "invalid" or contact_domain.endswith(".invalid"):
                raise SECConfigurationError(
                    "SEC_USER_AGENT must use an operator-configured monitored contact"
                )
        if self.settings.sec_request_timeout <= 0 or self.settings.sec_max_retries < 0 or self.settings.sec_max_response_bytes < 1:
            raise SECConfigurationError("SEC timeout, retry, and response-size settings must be positive and bounded")
        if self.settings.sec_retry_after_max_seconds <= 0:
            raise SECConfigurationError("SEC Retry-After maximum must be positive")
        self._limiter = rate_limiter or SEC_RATE_LIMITER
        self._sleep = sleeper
        self._random = random_value
        self._now = now
        self._client = httpx.Client(
            timeout=self.settings.sec_request_timeout,
            follow_redirects=False,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "SECEDGARClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def get_company_tickers(self) -> SECResponse:
        return self._get("https://www.sec.gov/files/company_tickers.json", SECRequestKind.COMPANY_TICKERS)

    def get_submissions(self, cik: str | int, *, expected_accession: str | None = None) -> SECResponse:
        normalized = _normalize_cik(cik)
        if expected_accession is not None and not _ACCESSION_RE.fullmatch(expected_accession):
            raise SECRequestError("accession number has an invalid format")
        return self._get(f"https://data.sec.gov/submissions/CIK{normalized}.json",
                         SECRequestKind.SUBMISSIONS, expected_cik=normalized,
                         expected_accession=expected_accession)

    def get_additional_submissions(self, cik: str | int, filename: str) -> SECResponse:
        normalized = _normalize_cik(cik)
        if (
            not isinstance(filename, str)
            or not _ADDITIONAL_SUBMISSIONS_RE.fullmatch(filename)
            or not filename.startswith(f"CIK{normalized}-")
        ):
            raise SECRequestError("additional submissions filename does not match the requested CIK")
        return self._get(
            f"https://data.sec.gov/submissions/{filename}",
            SECRequestKind.ADDITIONAL_SUBMISSIONS,
        )

    def get_company_facts(self, cik: str | int, *, expected_accession: str | None = None) -> SECResponse:
        normalized = _normalize_cik(cik)
        if expected_accession is not None and not _ACCESSION_RE.fullmatch(expected_accession):
            raise SECRequestError("accession number has an invalid format")
        return self._get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{normalized}.json",
                         SECRequestKind.COMPANY_FACTS, expected_cik=normalized,
                         expected_accession=expected_accession)

    def get_filing_document(self, cik: str | int, accession: str, filename: str) -> SECResponse:
        normalized_cik = _normalize_cik(cik)
        if not _ACCESSION_RE.fullmatch(accession):
            raise SECRequestError("accession number has an invalid format")
        if not _FILENAME_RE.fullmatch(filename) or filename in {".", ".."}:
            raise SECRequestError("filing filename is invalid")
        archive_cik = str(int(normalized_cik))
        accession_path = accession.replace("-", "")
        url = f"https://www.sec.gov/Archives/edgar/data/{archive_cik}/{accession_path}/{filename}"
        return self._get(url, SECRequestKind.FILING_DOCUMENT)

    def _get(self, url: str, kind: SECRequestKind, *, expected_cik: str | None = None,
             expected_accession: str | None = None) -> SECResponse:
        url = validate_sec_url(url)
        headers = {"User-Agent": self.user_agent, "Accept-Encoding": "identity",
                   "Accept": "application/json" if kind is not SECRequestKind.FILING_DOCUMENT else "application/xml, text/xml, text/plain, */*"}
        last_error: Exception | None = None
        for retry_index in range(self.settings.sec_max_retries + 1):
            self._limiter.acquire()
            request = self._client.build_request("GET", url, headers=headers,
                                                 timeout=self.settings.sec_request_timeout)
            try:
                response = self._client.send(request, stream=True, follow_redirects=False)
                try:
                    status = response.status_code
                    content_type = response.headers.get("content-type")
                    content_encoding = response.headers.get("content-encoding")
                    if status == 403:
                        raise SECForbiddenError("SEC denied the request (HTTP 403); no retry was attempted")
                    if status == 404:
                        raise SECNotFoundError("SEC resource was not found (HTTP 404)")
                    if status == 429:
                        if retry_index >= self.settings.sec_max_retries:
                            raise SECRateLimitError("SEC rate limit remained after bounded retries")
                        delay = self._retry_after(response.headers.get("retry-after"))
                        response.close()
                        self._sleep(delay if delay is not None else self._backoff(retry_index))
                        continue
                    if 500 <= status <= 599:
                        last_error = SECRequestError(f"SEC server returned HTTP {status}")
                        if retry_index >= self.settings.sec_max_retries:
                            raise last_error
                        delay = self._retry_after(response.headers.get("retry-after"))
                        response.close()
                        self._sleep(delay if delay is not None else self._backoff(retry_index))
                        continue
                    if 300 <= status <= 399:
                        raise SECRequestError("SEC redirects are not followed; validate and request the target explicitly")
                    if status != 200:
                        raise SECRequestError(f"SEC returned non-retryable HTTP status {status}")
                    chunks: list[bytes] = []
                    total = 0
                    response_chunks = (
                        (response.content,)
                        if response.is_stream_consumed
                        else response.iter_raw()
                    )
                    for chunk in response_chunks:
                        total += len(chunk)
                        if total > self.settings.sec_max_response_bytes:
                            raise SECResponseTooLargeError()
                        chunks.append(chunk)
                    body = b"".join(chunks)
                finally:
                    response.close()
                validated = SECResponseValidator.validate(
                    status_code=status, content_type=content_type, body=body,
                    request_kind=kind, max_response_bytes=self.settings.sec_max_response_bytes,
                    expected_cik=expected_cik, expected_accession=expected_accession,
                    content_encoding=content_encoding,
                )
                return SECResponse(
                    status_code=status, content_type=content_type, response_size=len(body),
                    sha256=hashlib.sha256(body).hexdigest(), request_url=url,
                    received_at=self._now().astimezone(timezone.utc), body=validated.body,
                    json_data=validated.json_data,
                )
            except (SECForbiddenError, SECNotFoundError, SECRateLimitError,
                    SECResponseValidationError, SECRequestError):
                raise
            except httpx.TimeoutException as exc:
                last_error = exc
                if retry_index >= self.settings.sec_max_retries:
                    raise SECTimeoutError("SEC request timed out after bounded retries") from exc
                self._sleep(self._backoff(retry_index))
            except httpx.NetworkError as exc:
                last_error = exc
                if retry_index >= self.settings.sec_max_retries:
                    raise SECRequestError("SEC connection failed after bounded retries") from exc
                self._sleep(self._backoff(retry_index))
            except httpx.HTTPError as exc:
                raise SECRequestError("SEC HTTP transport failed") from exc
        raise SECRequestError("SEC request failed after bounded retries") from last_error

    def _backoff(self, retry_index: int) -> float:
        base = min(0.5 * (2 ** retry_index), 30.0)
        jitter_sample = min(max(float(self._random()), 0.0), 1.0)
        return base + (jitter_sample * min(base * 0.25, 1.0))

    def _retry_after(self, value: str | None) -> float | None:
        if value is None:
            return None
        value = value.strip()
        try:
            seconds = float(value)
            if not math.isfinite(seconds) or seconds < 0:
                return None
        except ValueError:
            try:
                retry_at = parsedate_to_datetime(value)
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=timezone.utc)
                seconds = (retry_at - self._now()).total_seconds()
                if seconds < 0:
                    return None
            except (IndexError, TypeError, ValueError, OverflowError):
                return None
        if seconds > self.settings.sec_retry_after_max_seconds:
            raise SECRetryAfterTooLongError(
                "SEC Retry-After exceeds the configured maximum; retry was deferred"
            )
        return seconds

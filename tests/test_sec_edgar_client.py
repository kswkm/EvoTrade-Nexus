from __future__ import annotations

import hashlib
import gzip
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from app.core.config import Settings
from app.services.sec_edgar_client import (
    SECConfigurationError,
    SECEDGARClient,
    SECForbiddenError,
    SECNotFoundError,
    SECRateLimitError,
    SECRequestError,
    SECResponseValidationError,
    SECResponseTooLargeError,
    SECRetryAfterTooLongError,
    SECTimeoutError,
    validate_sec_url,
)
from app.services.sec_rate_limiter import SECRateLimiter
from app.services.sec_response_validator import SECResponseKind


USER_AGENT = "EvoTrade-Nexus/2.3 (test-contact@example.invalid)"


class NoWaitLimiter:
    def __init__(self):
        self.calls = 0

    def acquire(self):
        self.calls += 1


def make_settings(**overrides):
    values = dict(sec_user_agent=USER_AGENT, sec_request_timeout=1,
                  sec_max_retries=2, sec_max_response_bytes=1024,
                  sec_retry_after_max_seconds=60)
    values.update(overrides)
    return Settings(_env_file=None, **values)


def response(status=200, payload=None, *, content_type="application/json", headers=None, content=None):
    body = content if content is not None else json.dumps(payload).encode()
    return httpx.Response(status, content=body, headers={"content-type": content_type, **(headers or {})})


def facts(cik="0000320193"):
    return {"cik": int(cik), "entityName": "Synthetic fixture", "facts": {"us-gaap": {}}}


def test_only_typed_sec_https_urls_are_allowed():
    assert validate_sec_url("https://www.sec.gov/files/company_tickers.json")
    assert validate_sec_url("https://data.sec.gov/submissions/CIK0000320193.json")
    invalid = [
        "http://www.sec.gov/files/company_tickers.json",
        "https://evil.example/files/company_tickers.json",
        "https://sec.gov/files/company_tickers.json",
        "https://www.sec.gov.evil.example/files/company_tickers.json",
        "https://user@www.sec.gov/files/company_tickers.json",
        "https://www.sec.gov:8443/files/company_tickers.json",
        "https://www.sec.gov/files/company_tickers.json?token=secret",
        "https://data.sec.gov/submissions/../companyfacts/CIK0000320193.json",
        "https://www.sec.gov/%66iles/company_tickers.json",
    ]
    for url in invalid:
        with pytest.raises(SECRequestError):
            validate_sec_url(url)


def test_missing_or_invalid_user_agent_fails_before_transport(caplog):
    calls = []
    transport = httpx.MockTransport(lambda request: calls.append(request) or response(payload=facts()))
    with pytest.raises(SECConfigurationError):
        SECEDGARClient(settings=make_settings(sec_user_agent=""), transport=transport)
    with pytest.raises(SECConfigurationError):
        SECEDGARClient(settings=make_settings(sec_user_agent="EvoTrade only"), transport=transport)
    with pytest.raises(SECConfigurationError) as exc:
        SECEDGARClient(
            settings=make_settings(sec_user_agent="EvoTrade-Nexus/2.3 (contact@bad..example)"),
            transport=transport,
        )
    assert "contact@bad..example" not in str(exc.value)
    with pytest.raises(SECConfigurationError):
        SECEDGARClient(
            settings=make_settings(sec_user_agent="EvoTrade-Nexus/2.3 (.contact@example.com)"),
            transport=transport,
        )
    assert calls == []
    assert "test-contact@example.invalid" not in caplog.text


def test_invalid_test_contact_cannot_be_used_in_production():
    calls = []
    with pytest.raises(SECConfigurationError, match="operator-configured"):
        SECEDGARClient(
            settings=make_settings(app_env="production"),
            transport=httpx.MockTransport(
                lambda request: calls.append(request) or response(payload=facts())
            ),
        )
    assert calls == []


def test_sec_operational_settings_are_read_from_environment(monkeypatch):
    monkeypatch.setenv("SEC_RETRY_AFTER_MAX_SECONDS", "45")
    monkeypatch.setenv("SEC_APPROVED_CIKS", "1, 2")
    monkeypatch.setenv("SEC_RAW_PAYLOAD_ROOT", "C:\\sec-payloads")
    monkeypatch.setenv("SEC_RAW_PAYLOAD_MAX_BYTES", "4096")

    settings = Settings(_env_file=None)

    assert settings.sec_retry_after_max_seconds == 45
    assert settings.sec_approved_ciks == "1, 2"
    assert settings.sec_raw_payload_root == "C:\\sec-payloads"
    assert settings.sec_raw_payload_max_bytes == 4096


def test_valid_request_preserves_body_metadata_and_user_agent():
    body = b'{ "cik": 320193, "entityName": "fixture", "facts": {} }'
    seen = []

    def handler(request):
        seen.append(request)
        return response(content=body)

    client = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(handler), rate_limiter=NoWaitLimiter())
    result = client.get_company_facts("320193")
    assert result.body == body
    assert result.sha256 == hashlib.sha256(body).hexdigest()
    assert result.response_size == len(body)
    assert result.request_url.endswith("/CIK0000320193.json")
    assert result.received_at.tzinfo == timezone.utc
    assert seen[0].headers["user-agent"] == USER_AGENT
    assert seen[0].headers["accept-encoding"] == "identity"
    assert seen[0].method == "GET"
    client.close()


def test_typed_endpoints_and_identity_validation():
    def handler(request):
        if "submissions" in request.url.path:
            return response(payload={"cik": 320193, "name": "fixture", "filings": {
                "recent": {"accessionNumber": ["0000320193-24-000001"]}}})
        return response(payload=facts())

    client = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(handler), rate_limiter=NoWaitLimiter())
    assert client.get_submissions(320193, expected_accession="0000320193-24-000001").json_data["cik"] == 320193
    with pytest.raises(SECResponseValidationError) as exc:
        client.get_submissions(320193, expected_accession="0000320193-24-999999")
    assert exc.value.kind is SECResponseKind.IDENTITY_MISMATCH
    client.close()


def test_additional_submissions_file_is_typed_and_cik_bound():
    body = (
        Path(__file__).parent
        / "fixtures"
        / "sec_edgar"
        / "submissions_CIK0000000001-001.json"
    ).read_bytes()
    seen = []
    client = SECEDGARClient(
        settings=make_settings(),
        transport=httpx.MockTransport(
            lambda request: seen.append(request) or httpx.Response(
                200,
                content=body,
                headers={"content-type": "application/json"},
            )
        ),
        rate_limiter=NoWaitLimiter(),
    )
    result = client.get_additional_submissions(
        "1", "CIK0000000001-submissions-001.json"
    )
    assert result.body == body
    assert result.json_data["form"] == ["10-K", "10-K"]
    assert str(seen[0].url) == (
        "https://data.sec.gov/submissions/CIK0000000001-submissions-001.json"
    )
    with pytest.raises(SECRequestError):
        client.get_additional_submissions(
            "2", "CIK0000000001-submissions-001.json"
        )
    assert len(seen) == 1
    client.close()


def test_submissions_identity_can_match_historical_accession():
    client = SECEDGARClient(
        settings=make_settings(),
        transport=httpx.MockTransport(
            lambda request: response(payload={
                "cik": 320193,
                "name": "fixture",
                "filings": {"files": [{
                    "name": "CIK0000320193-submissions-001.json",
                    "accessionNumber": "0000320193-20-000001",
                }]},
            })
        ),
        rate_limiter=NoWaitLimiter(),
    )
    result = client.get_submissions(320193, expected_accession="0000320193-20-000001")
    assert result.status_code == 200
    client.close()


@pytest.mark.parametrize("status,error", [(403, SECForbiddenError), (404, SECNotFoundError)])
def test_forbidden_and_not_found_are_not_retried(status, error):
    calls = []
    client = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(
        lambda request: calls.append(request) or response(status, payload={"error": True})),
        rate_limiter=NoWaitLimiter(), sleeper=lambda _delay: pytest.fail("permanent status must not sleep/retry"))
    with pytest.raises(error):
        client.get_company_facts("320193")
    assert len(calls) == 1
    client.close()


def test_other_client_errors_are_permanent_and_not_retried():
    calls = []
    client = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(
        lambda request: calls.append(request) or response(400, payload={"error": True})),
        rate_limiter=NoWaitLimiter(), sleeper=lambda _: pytest.fail("400 must not retry"))
    with pytest.raises(SECRequestError, match="non-retryable HTTP status 400"):
        client.get_company_facts("320193")
    assert len(calls) == 1
    client.close()


def test_429_prefers_retry_after_and_uses_bounded_retries():
    calls, sleeps = [], []

    def handler(request):
        calls.append(request)
        if len(calls) < 3:
            return response(429, payload={"error": True}, headers={"Retry-After": "2"})
        return response(payload=facts())

    client = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(handler),
        rate_limiter=NoWaitLimiter(), sleeper=sleeps.append, random_value=lambda: 0.0)
    assert client.get_company_facts("320193").status_code == 200
    assert sleeps == [2.0, 2.0]
    assert len(calls) == 3
    client.close()


def test_429_exhaustion_is_explicit():
    calls = []
    client = SECEDGARClient(settings=make_settings(sec_max_retries=1), transport=httpx.MockTransport(
        lambda request: calls.append(request) or response(429, payload={})),
        rate_limiter=NoWaitLimiter(), sleeper=lambda _: None)
    with pytest.raises(SECRateLimitError):
        client.get_company_facts("320193")
    assert len(calls) == 2
    client.close()


def test_invalid_infinite_retry_after_uses_bounded_backoff():
    calls, sleeps = [], []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return response(429, payload={}, headers={"Retry-After": "inf"})
        return response(payload=facts())

    client = SECEDGARClient(
        settings=make_settings(sec_max_retries=1),
        transport=httpx.MockTransport(handler),
        rate_limiter=NoWaitLimiter(),
        sleeper=sleeps.append,
        random_value=lambda: 0.0,
    )
    assert client.get_company_facts("320193").status_code == 200
    assert sleeps == [0.5]
    client.close()


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("5", 5.0),
        ("60", 60.0),
        ("-1", None),
        ("invalid-date", None),
        ("inf", None),
        ("nan", None),
    ],
)
def test_retry_after_parsing_is_bounded_and_invalid_values_fall_back(header, expected):
    client = SECEDGARClient(
        settings=make_settings(),
        transport=httpx.MockTransport(lambda request: response(payload=facts())),
        rate_limiter=NoWaitLimiter(),
        sleeper=lambda _: None,
    )
    assert client._retry_after(header) == expected
    client.close()


@pytest.mark.parametrize("status", [429, 503])
def test_retry_after_above_limit_defers_without_sleep_or_retry(status):
    calls, sleeps = [], []
    client = SECEDGARClient(
        settings=make_settings(sec_max_retries=2, sec_retry_after_max_seconds=60),
        transport=httpx.MockTransport(
            lambda request: calls.append(request)
            or response(status, payload={}, headers={"Retry-After": "86400"})
        ),
        rate_limiter=NoWaitLimiter(),
        sleeper=sleeps.append,
    )
    with pytest.raises(SECRetryAfterTooLongError, match="retry was deferred"):
        client.get_company_facts("320193")
    assert len(calls) == 1
    assert sleeps == []
    client.close()


def test_retry_after_http_date_and_exponential_jitter_are_applied():
    calls, sleeps = [], []
    fixed_now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return response(429, payload={"error": True}, headers={"Retry-After": "Thu, 01 Jan 2026 00:00:03 GMT"})
        return response(500, payload={"error": True})

    client = SECEDGARClient(settings=make_settings(sec_max_retries=1), transport=httpx.MockTransport(handler),
        rate_limiter=NoWaitLimiter(), sleeper=sleeps.append, random_value=lambda: 1.0,
        now=lambda: fixed_now)
    with pytest.raises(SECRequestError):
        client.get_company_facts("320193")
    assert sleeps == [3.0]
    assert client._backoff(0) == 0.625
    client.close()


@pytest.mark.parametrize("status", [500, 503])
def test_server_errors_retry_with_exponential_backoff(status):
    calls, sleeps = [], []

    def handler(request):
        calls.append(request)
        return response(status, payload={"error": True})

    client = SECEDGARClient(settings=make_settings(sec_max_retries=2), transport=httpx.MockTransport(handler),
        rate_limiter=NoWaitLimiter(), sleeper=sleeps.append, random_value=lambda: 0.0)
    with pytest.raises(SECRequestError):
        client.get_company_facts("320193")
    assert len(calls) == 3
    assert sleeps == [0.5, 1.0]
    client.close()


def test_timeout_and_connection_errors_retry_boundedly():
    calls = []

    def timeout_handler(request):
        calls.append(request)
        raise httpx.ReadTimeout("synthetic timeout", request=request)

    client = SECEDGARClient(settings=make_settings(sec_max_retries=1), transport=httpx.MockTransport(timeout_handler),
        rate_limiter=NoWaitLimiter(), sleeper=lambda _: None)
    with pytest.raises(SECTimeoutError):
        client.get_company_facts("320193")
    assert len(calls) == 2
    client.close()

    calls.clear()
    def connection_handler(request):
        calls.append(request)
        raise httpx.ConnectError("synthetic connection error", request=request)

    client = SECEDGARClient(settings=make_settings(sec_max_retries=1), transport=httpx.MockTransport(connection_handler),
        rate_limiter=NoWaitLimiter(), sleeper=lambda _: None)
    with pytest.raises(SECRequestError, match="connection failed"):
        client.get_company_facts("320193")
    assert len(calls) == 2
    client.close()


@pytest.mark.parametrize("body,content_type,kind", [
    (b"", "application/json", SECResponseKind.EMPTY),
    (b"not-json", "application/json", SECResponseKind.MALFORMED),
    (b"[]", "application/json", SECResponseKind.UNEXPECTED),
    (b"{}", "application/json", SECResponseKind.EMPTY),
    (b'{"cik":320193,"facts":{}}', "text/html", SECResponseKind.UNEXPECTED),
])
def test_response_validator_rejects_empty_malformed_and_unexpected(body, content_type, kind):
    client = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(
        lambda request: response(content=body, content_type=content_type)), rate_limiter=NoWaitLimiter())
    with pytest.raises(SECResponseValidationError) as exc:
        client.get_company_facts("320193")
    assert exc.value.kind is kind
    client.close()


def test_oversized_and_mismatched_identity_are_rejected():
    client = SECEDGARClient(settings=make_settings(sec_max_response_bytes=1024), transport=httpx.MockTransport(
        lambda request: response(content=b" " * 1025)), rate_limiter=NoWaitLimiter())
    with pytest.raises(SECResponseTooLargeError):
        client.get_company_facts("320193")
    client.close()

    client = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(
        lambda request: response(payload=facts("0000789019"))), rate_limiter=NoWaitLimiter())
    with pytest.raises(SECResponseValidationError) as exc:
        client.get_company_facts("320193")
    assert exc.value.kind is SECResponseKind.IDENTITY_MISMATCH
    client.close()


def test_encoded_response_is_rejected_to_preserve_original_payload_bytes():
    client = SECEDGARClient(
        settings=make_settings(),
        transport=httpx.MockTransport(lambda request: httpx.Response(
            200,
            stream=httpx.ByteStream(gzip.compress(b'{"cik":320193,"facts":{}}')),
            headers={"content-type": "application/json", "content-encoding": "gzip"},
        )),
        rate_limiter=NoWaitLimiter(),
    )
    with pytest.raises(SECResponseValidationError) as exc:
        client.get_company_facts("320193")
    assert exc.value.kind is SECResponseKind.UNEXPECTED
    client.close()


def test_redirect_is_never_followed():
    calls = []
    client = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(
        lambda request: calls.append(request) or httpx.Response(302, headers={"location": "https://evil.example/"})),
        rate_limiter=NoWaitLimiter())
    with pytest.raises(SECRequestError, match="redirects are not followed"):
        client.get_company_facts("320193")
    assert len(calls) == 1
    client.close()


def test_filing_document_is_raw_bytes_and_url_identifiers_are_validated():
    raw = b"<xbrl>synthetic fixture</xbrl>"
    calls = []
    client = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(
        lambda request: calls.append(request) or response(content=raw, content_type="application/xml")),
        rate_limiter=NoWaitLimiter())
    result = client.get_filing_document("320193", "0000320193-24-000001", "primary.xml")
    assert result.body == raw
    assert result.json_data is None
    assert result.sha256 == hashlib.sha256(raw).hexdigest()
    assert "/Archives/edgar/data/320193/000032019324000001/primary.xml" in str(calls[0].url)
    with pytest.raises(SECRequestError):
        client.get_filing_document("320193", "../bad", "../../secret")
    client.close()


def test_rate_limiter_is_shared_between_hosts_and_serializes_threads():
    class Clock:
        def __init__(self):
            self.value = 0.0

        def monotonic(self):
            return self.value

        def sleep(self, amount):
            self.value += amount

    clock = Clock()
    limiter = SECRateLimiter(10, monotonic=clock.monotonic, sleeper=clock.sleep)
    import threading
    threads = [threading.Thread(target=limiter.acquire) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert clock.value == pytest.approx(0.7)
    first = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(lambda request: response(payload=facts())), rate_limiter=limiter)
    second = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(lambda request: response(payload=facts())), rate_limiter=limiter)
    assert first._limiter is second._limiter
    shared_a = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(lambda request: response(payload=facts())))
    shared_b = SECEDGARClient(settings=make_settings(), transport=httpx.MockTransport(lambda request: response(payload=facts())))
    assert shared_a._limiter is shared_b._limiter
    first.close()
    second.close()
    shared_a.close()
    shared_b.close()


def test_rate_limiter_rejects_rates_above_sec_limit():
    with pytest.raises(ValueError):
        SECRateLimiter(10.1)

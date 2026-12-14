from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.services.sec_collection_policy import (
    SECCollectionPolicyError,
    normalize_cik,
    normalize_ticker,
)
from app.services.sec_filing_resolver import (
    SECFilingResolutionError,
    additional_submissions_filenames,
    resolve_allowed_filings,
    resolve_ticker_candidates,
)


FIXTURES = Path(__file__).parent / "fixtures" / "sec_edgar"
RECEIVED_AT = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)


def load_fixture(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_cik_and_ticker_normalization_is_explicit_and_fail_closed():
    assert normalize_cik(1) == "0000000001"
    assert normalize_cik(" 320193 ") == "0000320193"
    assert normalize_ticker(" syn.a ") == "SYN.A"
    for value in ("", "0", "12345678901", "12-3", True):
        with pytest.raises(SECCollectionPolicyError):
            normalize_cik(value)
    for value in ("", "SYN A", "../SYN", "A" * 16):
        with pytest.raises(SECCollectionPolicyError):
            normalize_ticker(value)


def test_ticker_mapping_returns_all_exact_candidates_without_asset_mapping():
    payload = load_fixture("company_tickers.json")
    candidates = resolve_ticker_candidates(payload, " syn ")
    assert [candidate.cik for candidate in candidates] == [
        "0000000001",
        "0000000002",
    ]
    exact_name = resolve_ticker_candidates(
        payload,
        "SYN",
        expected_company_name="  synthetic   issuer one ",
    )
    assert len(exact_name) == 1
    assert exact_name[0].cik == "0000000001"
    assert resolve_ticker_candidates(
        payload, "SYN", expected_company_name="Not the issuer"
    ) == ()


def test_recent_and_additional_filings_filter_deduplicate_and_preserve_pit_fields():
    submissions = load_fixture("submissions_CIK0000000001.json")
    additional = load_fixture("submissions_CIK0000000001-001.json")
    filenames = additional_submissions_filenames(submissions)
    assert filenames == ("CIK0000000001-submissions-001.json",)

    filings = resolve_allowed_filings(
        submissions,
        expected_cik="1",
        submissions_received_at=RECEIVED_AT,
        additional_payloads=((filenames[0], additional, RECEIVED_AT),),
    )
    assert len(filings) == 5
    assert {filing.form_type for filing in filings} == {
        "10-K",
        "10-Q",
        "10-K/A",
        "10-Q/A",
    }
    annual = next(
        filing for filing in filings
        if filing.accession_number == "0000000001-26-000001"
    )
    assert annual.source_files == (
        "submissions",
        "CIK0000000001-submissions-001.json",
    )
    assert annual.primary_document == "annual.htm"
    assert annual.accepted_at == datetime(2026, 3, 3, 14, 0, tzinfo=timezone.utc)
    assert annual.published_at is None
    assert annual.pit_usable_at is None
    assert annual.available_at == RECEIVED_AT
    assert annual.raw_metadata["form"] == "10-K"


def test_optional_filing_fields_are_not_required():
    filings = resolve_allowed_filings(
        {
            "filings": {
                "recent": {
                    "accessionNumber": ["0000000001-26-000001"],
                    "form": ["10-K"],
                    "filingDate": ["2026-03-03"],
                }
            }
        },
        expected_cik="1",
        submissions_received_at=RECEIVED_AT,
    )
    assert len(filings) == 1
    assert filings[0].report_date is None
    assert filings[0].accepted_at is None
    assert filings[0].primary_document is None


def test_malformed_filing_columns_and_duplicate_conflicts_fail_closed():
    with pytest.raises(SECFilingResolutionError, match="inconsistent lengths"):
        resolve_allowed_filings(
            {
                "filings": {
                    "recent": {
                        "accessionNumber": ["0000000001-26-000001"],
                        "form": ["10-K", "10-Q"],
                        "filingDate": ["2026-03-03"],
                    }
                }
            },
            expected_cik="1",
            submissions_received_at=RECEIVED_AT,
        )

    submissions = {
        "filings": {
            "recent": {
                "accessionNumber": ["0000000001-26-000001"],
                "form": ["10-K"],
                "filingDate": ["2026-03-03"],
                "primaryDocument": ["different.htm"],
            }
        }
    }
    additional = {
        "accessionNumber": ["0000000001-26-000001"],
        "form": ["10-K"],
        "filingDate": ["2026-03-03"],
        "primaryDocument": ["annual.htm"],
    }
    with pytest.raises(SECFilingResolutionError, match="conflicting"):
        resolve_allowed_filings(
            submissions,
            expected_cik="1",
            submissions_received_at=RECEIVED_AT,
            additional_payloads=(("extra.json", additional, RECEIVED_AT),),
        )


def test_filing_accession_must_match_requested_cik():
    with pytest.raises(SECFilingResolutionError, match="accession CIK"):
        resolve_allowed_filings(
            {
                "filings": {
                    "recent": {
                        "accessionNumber": ["0000000002-26-000001"],
                        "form": ["10-K"],
                        "filingDate": ["2026-03-03"],
                    }
                }
            },
            expected_cik="1",
            submissions_received_at=RECEIVED_AT,
        )

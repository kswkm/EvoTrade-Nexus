from __future__ import annotations

import pytest

from conftest import (
    UnsafePostgresTestDatabase,
    validate_postgres_server_identity,
    validate_postgres_test_urls,
)


VALID_URL = (
    "postgresql+psycopg://test-user:test-password@127.0.0.1:5433/"
    "evotrade_stage_3b2c_test"
)


def test_approved_postgres_16_test_target_is_accepted():
    url = validate_postgres_test_urls(VALID_URL, VALID_URL)
    assert url.port == 5433
    assert url.database == "evotrade_stage_3b2c_test"
    validate_postgres_server_identity(
        server_version_num=160016,
        database_name="evotrade_stage_3b2c_test",
        port=5433,
    )


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://test-user@127.0.0.1:5432/evotrade_stage_3b2c_test",
        "postgresql+psycopg://test-user@127.0.0.1:5433/evotrade",
        "postgresql+psycopg://test-user@db.example:5433/evotrade_stage_3b2c_test",
        "not-a-database-url",
        None,
    ],
)
def test_unsafe_database_urls_are_rejected_without_exposing_credentials(url):
    with pytest.raises(UnsafePostgresTestDatabase) as exc_info:
        validate_postgres_test_urls(url, url)
    assert "test-password" not in str(exc_info.value)


def test_runtime_and_test_urls_must_target_the_same_database():
    runtime_url = (
        "postgresql+psycopg://test-user@127.0.0.1:5433/another_database"
    )
    with pytest.raises(UnsafePostgresTestDatabase):
        validate_postgres_test_urls(VALID_URL, runtime_url)


@pytest.mark.parametrize(
    "version,database,port",
    [
        (170000, "evotrade_stage_3b2c_test", 5433),
        (160016, "evotrade", 5433),
        (160016, "evotrade_stage_3b2c_test", 5432),
    ],
)
def test_connected_server_identity_must_match_exact_allowlist(
    version,
    database,
    port,
):
    with pytest.raises(UnsafePostgresTestDatabase):
        validate_postgres_server_identity(
            server_version_num=version,
            database_name=database,
            port=port,
        )

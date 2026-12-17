from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool


ALLOWED_TEST_DATABASE = "evotrade_stage_3b2c_test"
ALLOWED_TEST_PORT = 5433
ALLOWED_POSTGRES_VERSION_NUM = 160016
EXPECTED_ALEMBIC_REVISION = "0007_fundamental_metric_registry"
APPEND_ONLY_TABLES = (
    "fundamental_entities",
    "fundamental_observations",
    "fundamental_collection_runs",
    "fundamental_collection_run_items",
    "fundamental_collection_run_observations",
    "fundamental_payload_objects",
    "fundamental_payload_manifests",
    "fundamental_collection_attempts",
    "fundamental_collection_attempt_events",
    "fundamental_collection_run_payloads",
    "fundamental_observation_payloads",
    "fundamental_observation_lineage",
    "metric_registries",
    "registry_metrics",
    "metric_definition_versions",
    "taxonomy_mapping_versions",
    "taxonomy_mapping_concepts",
    "policy_versions",
    "normalization_versions",
    "registry_snapshots",
    "registry_snapshot_memberships",
    "registry_snapshot_policy_refs",
    "registry_snapshot_dependencies",
    "registry_approvals",
    "registry_evidence",
    "registry_evidence_links",
    "registry_snapshot_lifecycle_events",
    "fundamental_observation_pit_assessments",
    "feature_run_registry_metrics",
    "feature_run_metric_observation_inputs",
    "feature_run_derived_metric_inputs",
)


class UnsafePostgresTestDatabase(ValueError):
    """The configured database is not the approved isolated PostgreSQL target."""


def _parse_database_url(value: str | None, *, label: str) -> URL:
    if not value:
        raise UnsafePostgresTestDatabase(f"{label} is not configured")
    try:
        url = make_url(value)
    except Exception as exc:
        raise UnsafePostgresTestDatabase(f"{label} is malformed") from exc
    host = (url.host or "").lower()
    if (
        not url.drivername.startswith("postgresql")
        or host not in {"localhost", "127.0.0.1", "::1"}
        or url.port != ALLOWED_TEST_PORT
        or url.database != ALLOWED_TEST_DATABASE
    ):
        raise UnsafePostgresTestDatabase(
            f"{label} must target the approved local PostgreSQL test database"
        )
    return url


def validate_postgres_test_urls(
    test_database_url: str | None,
    runtime_database_url: str | None,
) -> URL:
    """Reject unsafe endpoints before opening a database connection."""
    test_url = _parse_database_url(
        test_database_url,
        label="EVOTRADE_TEST_DATABASE_URL",
    )
    if runtime_database_url:
        runtime_url = _parse_database_url(
            runtime_database_url,
            label="DATABASE_URL",
        )
        if (runtime_url.host, runtime_url.port, runtime_url.database) != (
            test_url.host,
            test_url.port,
            test_url.database,
        ):
            raise UnsafePostgresTestDatabase(
                "DATABASE_URL and EVOTRADE_TEST_DATABASE_URL target different databases"
            )
    return test_url


def validate_postgres_server_identity(
    *,
    server_version_num: int | str,
    database_name: str,
    port: int,
) -> None:
    """Require the exact approved server identity after connecting."""
    if (
        str(server_version_num) != str(ALLOWED_POSTGRES_VERSION_NUM)
        or database_name != ALLOWED_TEST_DATABASE
        or port != ALLOWED_TEST_PORT
    ):
        raise UnsafePostgresTestDatabase(
            "connected server is not PostgreSQL 16.16 on the approved test database"
        )


def _append_only_row_counts(engine) -> tuple[int, ...]:
    with engine.connect() as connection:
        return tuple(
            connection.execute(
                text(f'SELECT count(*) FROM "{table_name}"')
            ).scalar_one()
            for table_name in APPEND_ONLY_TABLES
        )


@pytest.fixture
def postgres_test_database() -> Iterator[tuple[object, sessionmaker]]:
    test_database_url = os.environ.get("EVOTRADE_TEST_DATABASE_URL")
    runtime_database_url = os.environ.get("DATABASE_URL")
    try:
        if runtime_database_url is None:
            from app.core.config import Settings

            runtime_database_url = Settings().database_url
        safe_url = validate_postgres_test_urls(
            test_database_url,
            runtime_database_url,
        )
    except UnsafePostgresTestDatabase as exc:
        pytest.fail(str(exc), pytrace=False)

    engine = create_engine(safe_url, poolclass=NullPool, hide_parameters=True)
    test_connection = None
    test_transaction = None
    initial_row_counts = None
    try:
        with engine.connect() as probe:
            with probe.begin():
                probe.execute(text("SET TRANSACTION READ ONLY"))
                identity = probe.execute(
                    text(
                        "SELECT current_setting('server_version_num'), "
                        "current_database(), inet_server_port()"
                    )
                ).one()
                try:
                    validate_postgres_server_identity(
                        server_version_num=identity[0],
                        database_name=identity[1],
                        port=identity[2],
                    )
                except UnsafePostgresTestDatabase as exc:
                    pytest.fail(str(exc), pytrace=False)
                revision = probe.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one_or_none()
                if revision != EXPECTED_ALEMBIC_REVISION:
                    pytest.fail(
                        "test database must be migrated to the current Alembic head",
                        pytrace=False,
                    )

        initial_row_counts = _append_only_row_counts(engine)
        test_connection = engine.connect()
        test_transaction = test_connection.begin()
        test_sessions = sessionmaker(
            bind=test_connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        yield engine, test_sessions
    finally:
        if test_transaction is not None and test_transaction.is_active:
            test_transaction.rollback()
        if test_connection is not None:
            test_connection.close()
        if initial_row_counts is not None:
            final_row_counts = _append_only_row_counts(engine)
            if final_row_counts != initial_row_counts:
                pytest.fail(
                    "PostgreSQL test transaction changed persistent append-only row counts",
                    pytrace=False,
                )
        engine.dispose()

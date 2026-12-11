"""Read-only comparison of a database with the original SQLAlchemy schema.

This command never stamps a revision and never changes application tables or
data. Review the complete comparison before running an explicit Alembic stamp.
"""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import Boolean, Column, Float, Index, Integer, MetaData, String, Table, Text, create_engine, inspect, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import get_settings  # noqa: E402


BASELINE_REVISION = "0001_legacy_baseline"


def legacy_metadata() -> MetaData:
    """Frozen shape represented by 0001, independent of current ORM models."""
    metadata = MetaData()
    definitions = {
        "market_bars": [
            Column("id", Integer, primary_key=True), Column("symbol", String(16), nullable=False),
            Column("timestamp", String(32), nullable=False), Column("open", Float, nullable=False),
            Column("high", Float, nullable=False), Column("low", Float, nullable=False),
            Column("close", Float, nullable=False), Column("volume", Integer, nullable=False),
            Column("source", String(32), nullable=False),
        ],
        "accounts": [
            Column("id", Integer, primary_key=True), Column("account_id", String(64), nullable=False),
            Column("cash", Float, nullable=False), Column("equity", Float, nullable=False),
            Column("emergency_stop", Boolean, nullable=False), Column("status", String(32), nullable=False),
        ],
        "positions": [
            Column("id", Integer, primary_key=True), Column("account_id", String(64), nullable=False),
            Column("symbol", String(16), nullable=False), Column("quantity", Integer, nullable=False),
            Column("average_cost", Float, nullable=False), Column("market_value", Float, nullable=False),
        ],
        "orders": [
            Column("id", Integer, primary_key=True), Column("symbol", String(16), nullable=False),
            Column("side", String(8), nullable=False), Column("quantity", Integer, nullable=False),
            Column("status", String(16), nullable=False), Column("order_value", Float, nullable=False),
            Column("strategy_version", String(32), nullable=False), Column("notes", Text, nullable=True),
        ],
        "strategy_decisions": [
            Column("id", Integer, primary_key=True), Column("symbol", String(16), nullable=False),
            Column("strategy_name", String(64), nullable=False), Column("direction", String(16), nullable=False),
            Column("confidence", Float, nullable=False), Column("rationale", Text, nullable=False),
            Column("approved", Boolean, nullable=False),
        ],
        "strategy_versions": [
            Column("id", Integer, primary_key=True), Column("strategy_name", String(64), nullable=False),
            Column("version", String(32), nullable=False), Column("summary", Text, nullable=False),
            Column("status", String(32), nullable=False), Column("approved", Boolean, nullable=False),
            Column("backtest_return", Float, nullable=False), Column("walkforward_return", Float, nullable=False),
            Column("created_at", String(32), nullable=False),
        ],
        "trade_records": [
            Column("id", Integer, primary_key=True), Column("symbol", String(16), nullable=False),
            Column("side", String(8), nullable=False), Column("quantity", Integer, nullable=False),
            Column("price", Float, nullable=False), Column("strategy_version", String(32), nullable=False),
            Column("notes", Text, nullable=True), Column("timestamp", String(32), nullable=False),
        ],
        "experiments": [
            Column("id", Integer, primary_key=True), Column("experiment_id", String(32), nullable=False),
            Column("strategy_name", String(64), nullable=False), Column("hypothesis", Text, nullable=False),
            Column("baseline_return", Float, nullable=False), Column("candidate_return", Float, nullable=False),
            Column("winner", String(32), nullable=False), Column("status", String(32), nullable=False),
        ],
    }
    tables = {name: Table(name, metadata, *columns) for name, columns in definitions.items()}
    for name, columns in {
        "market_bars": [("id", False), ("symbol", False), ("timestamp", False)],
        "accounts": [("id", False), ("account_id", True)],
        "positions": [("id", False), ("account_id", False), ("symbol", False)],
        "orders": [("id", False), ("symbol", False)],
        "strategy_decisions": [("id", False), ("symbol", False)],
        "strategy_versions": [("id", False), ("strategy_name", False)],
        "trade_records": [("id", False), ("symbol", False)],
        "experiments": [("id", False), ("experiment_id", True), ("strategy_name", False)],
    }.items():
        for column, unique in columns:
            Index(f"ix_{name}_{column}", tables[name].c[column], unique=unique)
    return metadata


def _type_signature(column_type) -> tuple[object, ...]:
    if isinstance(column_type, Float):
        # PostgreSQL reflects SQLAlchemy Float() as DOUBLE PRECISION (53-bit).
        precision = getattr(column_type, "precision", None)
        return ("float", 53 if precision is None else precision)
    return (
        column_type._type_affinity,
        getattr(column_type, "length", None),
        getattr(column_type, "precision", None),
        getattr(column_type, "scale", None),
    )


def compare_schema(connection) -> list[str]:
    inspector = inspect(connection)
    metadata = legacy_metadata()
    expected_tables = set(metadata.tables)
    actual_tables = set(inspector.get_table_names(schema="public")) - {"alembic_version"}
    errors: list[str] = []

    for table_name in sorted(expected_tables - actual_tables):
        errors.append(f"missing table: {table_name}")
    for table_name in sorted(actual_tables - expected_tables):
        errors.append(f"unexpected table: {table_name}")

    for table_name in sorted(expected_tables & actual_tables):
        expected = metadata.tables[table_name]
        actual_columns = {column["name"]: column for column in inspector.get_columns(table_name, schema="public")}
        expected_columns = {column.name: column for column in expected.columns}

        for column_name in sorted(expected_columns.keys() - actual_columns.keys()):
            errors.append(f"{table_name}: missing column {column_name}")
        for column_name in sorted(actual_columns.keys() - expected_columns.keys()):
            errors.append(f"{table_name}: unexpected column {column_name}")
        for column_name in sorted(expected_columns.keys() & actual_columns.keys()):
            expected_column = expected_columns[column_name]
            actual_column = actual_columns[column_name]
            if _type_signature(expected_column.type) != _type_signature(actual_column["type"]):
                errors.append(
                    f"{table_name}.{column_name}: type mismatch; expected "
                    f"{expected_column.type}, found {actual_column['type']}"
                )
            if expected_column.nullable != actual_column["nullable"]:
                errors.append(
                    f"{table_name}.{column_name}: nullability mismatch; expected "
                    f"nullable={expected_column.nullable}, found nullable={actual_column['nullable']}"
                )

        expected_pk = tuple(sorted(column.name for column in expected.primary_key.columns))
        actual_pk = tuple(sorted((inspector.get_pk_constraint(table_name, schema="public") or {}).get("constrained_columns") or []))
        if expected_pk != actual_pk:
            errors.append(f"{table_name}: primary key mismatch; expected {expected_pk}, found {actual_pk}")

        expected_indexes = {
            (index.name, tuple(column.name for column in index.columns), bool(index.unique))
            for index in expected.indexes
        }
        actual_indexes = {
            (index["name"], tuple(index.get("column_names") or []), bool(index.get("unique")))
            for index in inspector.get_indexes(table_name, schema="public")
        }
        for index in sorted(expected_indexes - actual_indexes):
            errors.append(f"{table_name}: missing index {index}")
        for index in sorted(actual_indexes - expected_indexes):
            errors.append(f"{table_name}: unexpected index {index}")

    if "alembic_version" in set(inspector.get_table_names(schema="public")):
        revisions = connection.execute(text("SELECT version_num FROM public.alembic_version")).scalars().all()
        if revisions and revisions != [BASELINE_REVISION]:
            errors.append(f"alembic_version is already at {revisions}; expected empty or {BASELINE_REVISION}")

    return errors


def main() -> int:
    url = make_url(get_settings().database_url)
    print(f"Read-only schema target: {url.drivername}://{url.host}:{url.port}/{url.database}")
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.exec_driver_sql("SET TRANSACTION READ ONLY")
                errors = compare_schema(connection)
            finally:
                transaction.rollback()
    finally:
        engine.dispose()

    if errors:
        print("Legacy baseline verification FAILED:")
        for error in errors:
            print(f"- {error}")
        print("No stamp was performed and no database changes were made.")
        return 1

    print("Legacy schema matches the baseline. No stamp was performed and no database changes were made.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

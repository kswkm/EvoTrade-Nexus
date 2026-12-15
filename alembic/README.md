# Database schema management

Database schema changes are managed by Alembic. Application startup does not
create or alter tables.

## New, empty PostgreSQL database

Point `DATABASE_URL` at a dedicated empty database and run:

```powershell
python -m alembic upgrade head
```

The legacy baseline revision refuses to run when it detects any existing
application table. It creates only the original repository tables on an empty
database.

## Existing database

Do not run `alembic upgrade` or `alembic stamp` first. Point `DATABASE_URL` at
the intended database and run the read-only comparison:

```powershell
python scripts/verify_legacy_schema.py
```

The verifier compares public table names, columns, types, nullability, primary
keys, indexes, and the existing Alembic revision. It opens a read-only
transaction, does not inspect business rows, and never stamps a revision. A
failed or unavailable comparison means no stamp is allowed.

After independently reviewing a successful comparison and taking the required
backup, an operator may explicitly mark the matching existing schema:

```powershell
python -m alembic stamp 0001_legacy_baseline
python -m alembic upgrade head
```

Stamping writes only Alembic's version marker; it does not execute the baseline
table creation. Do not stamp a database that has not passed the comparison.

The baseline's downgrade is deliberately blocked to prevent accidental removal
of legacy tables and data. Follow-up revisions should use reviewed,
data-preserving upgrades; avoid destructive downgrades after application data
has been written.

## PostgreSQL integration tests

Database-backed pytest fixtures require both `EVOTRADE_TEST_DATABASE_URL` and
`DATABASE_URL` to target the local `evotrade_stage_3b2c_test` database on port
5433. The fixture verifies the connected server is PostgreSQL 16.16 and the
schema is at the current Alembic head before running a test. It wraps each
test's database writes in an outer transaction and rolls them back; payload
files are confined to that test's temporary directory. Do not point either
variable at a development, production, or PostgreSQL 17 database.

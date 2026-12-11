"""Create the repository's legacy schema on a fresh database.

Existing databases must be compared with scripts/verify_legacy_schema.py and
stamped explicitly. This revision refuses to run over a partial or existing
legacy schema.
"""

from alembic import op
import sqlalchemy as sa


revision = "0001_legacy_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names()) - {"alembic_version"}
    if existing:
        raise RuntimeError(
            "Application tables already exist. Do not run the baseline "
            "migration against an existing database. Run the read-only schema "
            "verification procedure, review its output, then explicitly stamp "
            f"{revision}. Existing tables detected: {sorted(existing)}"
        )

    op.create_table(
        "market_bars",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("timestamp", sa.String(length=32), nullable=False),
        sa.Column("open", sa.Float(), nullable=False),
        sa.Column("high", sa.Float(), nullable=False),
        sa.Column("low", sa.Float(), nullable=False),
        sa.Column("close", sa.Float(), nullable=False),
        sa.Column("volume", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_market_bars_id", "market_bars", ["id"], unique=False)
    op.create_index("ix_market_bars_symbol", "market_bars", ["symbol"], unique=False)
    op.create_index("ix_market_bars_timestamp", "market_bars", ["timestamp"], unique=False)

    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.String(length=64), nullable=False),
        sa.Column("cash", sa.Float(), nullable=False),
        sa.Column("equity", sa.Float(), nullable=False),
        sa.Column("emergency_stop", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_accounts_id", "accounts", ["id"], unique=False)
    op.create_index("ix_accounts_account_id", "accounts", ["account_id"], unique=True)

    op.create_table(
        "positions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.String(length=64), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("average_cost", sa.Float(), nullable=False),
        sa.Column("market_value", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_positions_id", "positions", ["id"], unique=False)
    op.create_index("ix_positions_account_id", "positions", ["account_id"], unique=False)
    op.create_index("ix_positions_symbol", "positions", ["symbol"], unique=False)

    op.create_table(
        "orders",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("side", sa.String(length=8), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("order_value", sa.Float(), nullable=False),
        sa.Column("strategy_version", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_orders_id", "orders", ["id"], unique=False)
    op.create_index("ix_orders_symbol", "orders", ["symbol"], unique=False)

    op.create_table(
        "strategy_decisions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("strategy_name", sa.String(length=64), nullable=False),
        sa.Column("direction", sa.String(length=16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("approved", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_strategy_decisions_id", "strategy_decisions", ["id"], unique=False)
    op.create_index("ix_strategy_decisions_symbol", "strategy_decisions", ["symbol"], unique=False)

    op.create_table(
        "strategy_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("strategy_name", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("approved", sa.Boolean(), nullable=False),
        sa.Column("backtest_return", sa.Float(), nullable=False),
        sa.Column("walkforward_return", sa.Float(), nullable=False),
        sa.Column("created_at", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_strategy_versions_id", "strategy_versions", ["id"], unique=False)
    op.create_index("ix_strategy_versions_strategy_name", "strategy_versions", ["strategy_name"], unique=False)

    op.create_table(
        "trade_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("side", sa.String(length=8), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("strategy_version", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("timestamp", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trade_records_id", "trade_records", ["id"], unique=False)
    op.create_index("ix_trade_records_symbol", "trade_records", ["symbol"], unique=False)

    op.create_table(
        "experiments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("experiment_id", sa.String(length=32), nullable=False),
        sa.Column("strategy_name", sa.String(length=64), nullable=False),
        sa.Column("hypothesis", sa.Text(), nullable=False),
        sa.Column("baseline_return", sa.Float(), nullable=False),
        sa.Column("candidate_return", sa.Float(), nullable=False),
        sa.Column("winner", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_experiments_id", "experiments", ["id"], unique=False)
    op.create_index("ix_experiments_experiment_id", "experiments", ["experiment_id"], unique=True)
    op.create_index("ix_experiments_strategy_name", "experiments", ["strategy_name"], unique=False)


def downgrade() -> None:
    raise RuntimeError(
        "The legacy baseline is intentionally non-reversible to prevent an "
        "accidental drop of application tables and data."
    )

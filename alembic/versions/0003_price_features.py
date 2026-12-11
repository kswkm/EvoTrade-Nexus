"""Add immutable price feature definitions, runs, results, and input manifests."""

from alembic import op
import sqlalchemy as sa


revision = "0003_price_features"
down_revision = "0002_assets_market_revisions"
branch_labels = None
depends_on = None


DEFINITIONS = (
    ("momentum_3m", 1, "close_at_latest_available_session / close_at_or_before_3_calendar_month_anchor_from_latest_session - 1", {"calendar_months": 3, "anchor": "on_or_before_latest_available_session"}, "fraction", None),
    ("momentum_6m", 1, "close_at_latest_available_session / close_at_or_before_6_calendar_month_anchor_from_latest_session - 1", {"calendar_months": 6, "anchor": "on_or_before_latest_available_session"}, "fraction", None),
    ("momentum_12m", 1, "close_at_latest_available_session / close_at_or_before_12_calendar_month_anchor_from_latest_session - 1", {"calendar_months": 12, "anchor": "on_or_before_latest_available_session"}, "fraction", None),
    ("volatility_daily_annualized", 1, "sample_std(diff(log(close)), 252 returns) * sqrt(252)", {"return_observations": 252, "ddof": 1}, "fraction", 252),
    ("average_volume_20d", 1, "arithmetic_mean(volume, latest 20 trading sessions)", {"trading_sessions": 20}, "shares_per_session", None),
)


def upgrade() -> None:
    op.create_table(
        "feature_definitions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("feature_key", sa.String(length=64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("formula", sa.Text(), nullable=False),
        sa.Column("lookback", sa.JSON(), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("annualization_factor", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("version > 0", name="ck_feature_definitions_version_positive"),
        sa.CheckConstraint("annualization_factor IS NULL OR annualization_factor > 0", name="ck_feature_definitions_annualization_positive"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_feature_definitions_key_version", "feature_definitions", ["feature_key", "version"], unique=True)

    op.create_table(
        "feature_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("asset_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("data_cutoff_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("timeframe", sa.String(length=16), nullable=False),
        sa.Column("feed", sa.String(length=32), nullable=False),
        sa.Column("adjustment_type", sa.String(length=32), nullable=False),
        sa.Column("code_version", sa.String(length=64), nullable=False),
        sa.Column("calendar_version", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('SUCCEEDED', 'PARTIAL', 'FAILED')", name="ck_feature_runs_status"),
        sa.CheckConstraint("completed_at >= started_at", name="ck_feature_runs_time_order"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], name="fk_feature_runs_asset_id_assets", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feature_runs_asset_cutoff", "feature_runs", ["asset_id", "data_cutoff_at"])

    op.create_table(
        "asset_features",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("feature_run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("feature_definition_id", sa.Integer(), nullable=False),
        sa.Column("value", sa.Numeric(precision=24, scale=12), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("quality", sa.String(length=24), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("observation_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("observation_end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("data_cutoff_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.CheckConstraint("status IN ('CALCULATED', 'INSUFFICIENT_DATA', 'INVALID_DATA', 'DATA_GAP', 'FAILED')", name="ck_asset_features_status"),
        sa.CheckConstraint("quality IN ('VALID', 'DEGRADED', 'INVALID', 'UNAVAILABLE')", name="ck_asset_features_quality"),
        sa.CheckConstraint("(status = 'CALCULATED' AND value IS NOT NULL AND quality = 'VALID' AND reason IS NULL) OR (status <> 'CALCULATED' AND value IS NULL)", name="ck_asset_features_value_matches_status"),
        sa.ForeignKeyConstraint(["feature_run_id"], ["feature_runs.id"], name="fk_asset_features_feature_run_id_feature_runs", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["feature_definition_id"], ["feature_definitions.id"], name="fk_asset_features_feature_definition_id_feature_definitions", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_asset_features_run_definition", "asset_features", ["feature_run_id", "feature_definition_id"], unique=True)
    op.create_index("ix_asset_features_definition_cutoff", "asset_features", ["feature_definition_id", "data_cutoff_at"])

    op.create_table(
        "feature_run_inputs",
        sa.Column("feature_run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("market_bar_id", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.CheckConstraint("revision > 0", name="ck_feature_run_inputs_revision_positive"),
        sa.ForeignKeyConstraint(["feature_run_id"], ["feature_runs.id"], name="fk_feature_run_inputs_feature_run_id_feature_runs", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["market_bar_id"], ["market_bars.id"], name="fk_feature_run_inputs_market_bar_id_market_bars", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("feature_run_id", "market_bar_id"),
    )
    op.create_index("ix_feature_run_inputs_market_bar", "feature_run_inputs", ["market_bar_id"])

    definitions_table = sa.table(
        "feature_definitions",
        sa.column("feature_key", sa.String()), sa.column("version", sa.Integer()),
        sa.column("formula", sa.Text()), sa.column("lookback", sa.JSON()),
        sa.column("unit", sa.String()), sa.column("annualization_factor", sa.Integer()),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    from datetime import datetime, timezone

    op.bulk_insert(definitions_table, [
        {"feature_key": key, "version": version, "formula": formula, "lookback": lookback,
         "unit": unit, "annualization_factor": annualization, "created_at": datetime.now(timezone.utc)}
        for key, version, formula, lookback, unit, annualization in DEFINITIONS
    ])

    op.execute(
        """
        CREATE FUNCTION prevent_feature_history_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'feature definitions, results, and input manifests are immutable';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    for table in ("feature_definitions", "feature_runs", "asset_features", "feature_run_inputs"):
        op.execute(
            f"CREATE TRIGGER trg_immutable_{table} BEFORE UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION prevent_feature_history_mutation()"
        )

    op.execute(
        """
        CREATE FUNCTION validate_feature_run_input() RETURNS trigger AS $$
        DECLARE run_row feature_runs%ROWTYPE;
        DECLARE bar_row market_bars%ROWTYPE;
        BEGIN
            SELECT * INTO run_row FROM feature_runs WHERE id = NEW.feature_run_id;
            SELECT * INTO bar_row FROM market_bars WHERE id = NEW.market_bar_id;
            IF NOT FOUND OR bar_row.id IS NULL THEN
                RAISE EXCEPTION 'feature input market bar does not exist';
            END IF;
            IF bar_row.revision IS DISTINCT FROM NEW.revision THEN
                RAISE EXCEPTION 'feature input revision does not match immutable market bar';
            END IF;
            IF bar_row.asset_id IS DISTINCT FROM run_row.asset_id
               OR bar_row.timeframe IS DISTINCT FROM run_row.timeframe
               OR bar_row.feed IS DISTINCT FROM run_row.feed
               OR bar_row.adjustment_type IS DISTINCT FROM run_row.adjustment_type THEN
                RAISE EXCEPTION 'feature input does not match its run asset/feed/adjustment/timeframe';
            END IF;
            IF bar_row.bar_at IS NULL OR bar_row.available_at IS NULL
               OR bar_row.bar_at > run_row.data_cutoff_at
               OR bar_row.available_at > run_row.data_cutoff_at THEN
                RAISE EXCEPTION 'feature input is not available at the run data cutoff';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_validate_feature_run_input BEFORE INSERT ON feature_run_inputs "
        "FOR EACH ROW EXECUTE FUNCTION validate_feature_run_input()"
    )
    op.execute(
        """
        CREATE FUNCTION validate_asset_feature_run() RETURNS trigger AS $$
        DECLARE run_row feature_runs%ROWTYPE;
        BEGIN
            SELECT * INTO run_row FROM feature_runs WHERE id = NEW.feature_run_id;
            IF NOT FOUND OR NEW.data_cutoff_at IS DISTINCT FROM run_row.data_cutoff_at THEN
                RAISE EXCEPTION 'asset feature cutoff does not match its feature run';
            END IF;
            IF NEW.observation_end_at IS NOT NULL AND NEW.observation_end_at > run_row.data_cutoff_at THEN
                RAISE EXCEPTION 'asset feature observation ends after its data cutoff';
            END IF;
            IF NEW.source IS DISTINCT FROM ('market_bars:' || run_row.feed || ':' || run_row.adjustment_type) THEN
                RAISE EXCEPTION 'asset feature source does not match its feature run';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_validate_asset_feature_run BEFORE INSERT ON asset_features "
        "FOR EACH ROW EXECUTE FUNCTION validate_asset_feature_run()"
    )


def downgrade() -> None:
    raise RuntimeError("Feature definitions, results, and input history are immutable; this migration cannot be downgraded.")

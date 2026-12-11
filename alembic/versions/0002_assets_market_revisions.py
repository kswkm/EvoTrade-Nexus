"""Add canonical assets and immutable point-in-time market bar revisions.

Legacy symbol-based bars are deliberately left unlinked: without a reviewed
provider asset mapping and reliable historical ticker intervals, linking them
could assign old observations to the wrong security.
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_assets_market_revisions"
down_revision = "0001_legacy_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assets",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=True),
        sa.Column("asset_type", sa.String(length=8), nullable=True),
        sa.Column("exchange", sa.String(length=32), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("asset_type IS NULL OR asset_type IN ('STOCK', 'ETF', 'REIT')", name="ck_assets_asset_type"),
        sa.CheckConstraint("currency IS NULL OR length(currency) = 3", name="ck_assets_currency_length"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "asset_identifiers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("asset_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_asset_id", sa.String(length=128), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], name="fk_asset_identifiers_asset_id_assets", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_asset_identifiers_provider_id", "asset_identifiers", ["provider", "provider_asset_id"], unique=True)
    op.create_index("ix_asset_identifiers_asset", "asset_identifiers", ["asset_id"], unique=False)

    op.create_table(
        "asset_ticker_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("asset_identifier_id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("exchange", sa.String(length=32), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("valid_to IS NULL OR valid_to > valid_from", name="ck_asset_ticker_history_valid_range"),
        sa.ForeignKeyConstraint(["asset_identifier_id"], ["asset_identifiers.id"], name="fk_asset_ticker_history_identifier", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_asset_ticker_history_current_symbol",
        "asset_ticker_history",
        ["provider", "exchange", "symbol"],
        unique=True,
        postgresql_where=sa.text("valid_to IS NULL"),
    )
    op.create_index(
        "ix_asset_ticker_history_identity_period",
        "asset_ticker_history",
        ["asset_identifier_id", "valid_from", "valid_to"],
        unique=False,
    )

    # Add nullable columns first. Existing symbol-based rows remain untouched.
    with op.batch_alter_table("market_bars") as batch:
        batch.add_column(sa.Column("asset_id", sa.Uuid(as_uuid=True), nullable=True))
        batch.add_column(sa.Column("timeframe", sa.String(length=16), nullable=True))
        batch.add_column(sa.Column("bar_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("feed", sa.String(length=32), nullable=True))
        batch.add_column(sa.Column("adjustment_type", sa.String(length=32), nullable=True))
        batch.add_column(sa.Column("revision", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("supersedes_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("available_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True))

    # Validation checkpoint: the additive columns must not have inferred legacy IDs.
    bind = op.get_bind()
    unreviewed_links = bind.execute(
        sa.text("SELECT count(*) FROM market_bars WHERE asset_id IS NOT NULL")
    ).scalar_one()
    if unreviewed_links:
        raise RuntimeError("Unexpected market bar asset mappings; migration requires explicit reviewed mappings")

    op.create_foreign_key(
        "fk_market_bars_asset_id_assets", "market_bars", "assets", ["asset_id"], ["id"], ondelete="RESTRICT"
    )
    op.create_foreign_key(
        "fk_market_bars_supersedes_market_bars", "market_bars", "market_bars", ["supersedes_id"], ["id"], ondelete="RESTRICT"
    )
    op.create_check_constraint(
        "ck_market_bars_revision_positive", "market_bars", "revision IS NULL OR revision > 0"
    )
    op.create_check_constraint(
        "ck_market_bars_pit_metadata_complete",
        "market_bars",
        "asset_id IS NULL OR (timeframe IS NOT NULL AND bar_at IS NOT NULL AND feed IS NOT NULL "
        "AND adjustment_type IS NOT NULL AND revision IS NOT NULL AND available_at IS NOT NULL "
        "AND collected_at IS NOT NULL)",
    )
    op.create_index(
        "uq_market_bars_revision_key",
        "market_bars",
        ["asset_id", "timeframe", "feed", "adjustment_type", "bar_at", "revision"],
        unique=True,
        postgresql_where=sa.text(
            "asset_id IS NOT NULL AND timeframe IS NOT NULL AND feed IS NOT NULL "
            "AND adjustment_type IS NOT NULL AND bar_at IS NOT NULL AND revision IS NOT NULL"
        ),
    )
    op.create_index(
        "uq_market_bars_supersedes", "market_bars", ["supersedes_id"], unique=True,
        postgresql_where=sa.text("supersedes_id IS NOT NULL"),
    )
    op.create_index(
        "ix_market_bars_pit",
        "market_bars",
        ["asset_id", "timeframe", "feed", "adjustment_type", "bar_at", "available_at"],
        unique=False,
    )

    op.execute(
        """
        CREATE FUNCTION validate_market_bar_revision() RETURNS trigger AS $$
        DECLARE prior market_bars%ROWTYPE;
        BEGIN
            IF NEW.asset_id IS NULL OR NEW.timeframe IS NULL OR NEW.bar_at IS NULL
               OR NEW.feed IS NULL OR NEW.adjustment_type IS NULL OR NEW.revision IS NULL
               OR NEW.available_at IS NULL OR NEW.collected_at IS NULL THEN
                RAISE EXCEPTION 'new market bar revisions require complete asset and PIT metadata';
            END IF;
            IF NEW.revision = 1 AND NEW.supersedes_id IS NULL THEN
                RETURN NEW;
            END IF;
            IF NEW.supersedes_id IS NULL THEN
                RAISE EXCEPTION 'market bar revision greater than one must supersede a prior revision';
            END IF;
            SELECT * INTO prior FROM market_bars WHERE id = NEW.supersedes_id FOR UPDATE;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'superseded market bar revision does not exist';
            END IF;
            IF prior.asset_id IS DISTINCT FROM NEW.asset_id
               OR prior.timeframe IS DISTINCT FROM NEW.timeframe
               OR prior.feed IS DISTINCT FROM NEW.feed
               OR prior.adjustment_type IS DISTINCT FROM NEW.adjustment_type
               OR prior.bar_at IS DISTINCT FROM NEW.bar_at THEN
                RAISE EXCEPTION 'superseded revision belongs to a different market bar';
            END IF;
            IF prior.revision IS NULL OR NEW.revision <> prior.revision + 1 THEN
                RAISE EXCEPTION 'market bar revision must increment the superseded revision by one';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_validate_market_bar_revision BEFORE INSERT ON market_bars "
        "FOR EACH ROW EXECUTE FUNCTION validate_market_bar_revision()"
    )
    op.execute(
        """
        CREATE FUNCTION prevent_market_bar_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'market bar revisions are immutable; insert a superseding revision';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        "CREATE TRIGGER trg_prevent_market_bar_mutation BEFORE UPDATE OR DELETE ON market_bars "
        "FOR EACH ROW EXECUTE FUNCTION prevent_market_bar_mutation()"
    )


def downgrade() -> None:
    raise RuntimeError(
        "Market data and revision history are immutable. This migration cannot "
        "be downgraded because doing so would remove asset mappings or market data."
    )

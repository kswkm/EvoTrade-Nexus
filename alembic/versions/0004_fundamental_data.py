"""Add provider-neutral fundamental observations and collection history.

All changes are additive. Existing assets, market bars, and price-feature
tables and triggers are deliberately untouched.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0004_fundamental_data"
down_revision = "0003_price_features"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "fundamental_entities",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_entity_id", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=24), nullable=False),
        sa.Column("legal_name", sa.String(length=256), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("provider = lower(provider)", name="ck_fundamental_entities_provider_lowercase"),
        sa.CheckConstraint("length(trim(provider)) > 0", name="ck_fundamental_entities_provider_nonempty"),
        sa.CheckConstraint("length(trim(provider_entity_id)) > 0", name="ck_fundamental_entities_provider_id_nonempty"),
        sa.CheckConstraint("entity_type IN ('ISSUER', 'COMPANY', 'FUND', 'OTHER')", name="ck_fundamental_entities_type"),
        sa.CheckConstraint("provider <> 'sec_edgar' OR provider_entity_id ~ '^[0-9]{10}$'", name="ck_fundamental_entities_sec_cik_format"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_fundamental_entities_provider_id", "fundamental_entities", ["provider", "provider_entity_id"], unique=True)

    op.create_table(
        "fundamental_entity_assets",
        sa.Column("fundamental_entity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("asset_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("mapping_source", sa.String(length=128), nullable=False),
        sa.Column("mapping_quality", sa.String(length=24), nullable=False),
        sa.CheckConstraint("valid_to IS NULL OR valid_to > valid_from", name="ck_fundamental_entity_assets_valid_range"),
        sa.CheckConstraint("length(trim(mapping_source)) > 0", name="ck_fundamental_entity_assets_source_nonempty"),
        sa.CheckConstraint("mapping_quality IN ('VERIFIED', 'REVIEWED')", name="ck_fundamental_entity_assets_quality"),
        sa.ForeignKeyConstraint(["fundamental_entity_id"], ["fundamental_entities.id"], name="fk_fundamental_entity_assets_entity", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], name="fk_fundamental_entity_assets_asset", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("fundamental_entity_id", "asset_id", "valid_from"),
    )
    op.create_index("ix_fundamental_entity_assets_asset_period", "fundamental_entity_assets", ["asset_id", "valid_from", "valid_to"])

    op.create_table(
        "fundamental_collection_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scope", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("collector_version", sa.String(length=64), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("provider = lower(provider)", name="ck_fundamental_collection_runs_provider_lowercase"),
        sa.CheckConstraint("length(trim(provider)) > 0", name="ck_fundamental_collection_runs_provider_nonempty"),
        sa.CheckConstraint("completed_at >= started_at", name="ck_fundamental_collection_runs_time_order"),
        sa.CheckConstraint("status IN ('SUCCEEDED', 'PARTIAL', 'FAILED')", name="ck_fundamental_collection_runs_status"),
        sa.CheckConstraint("length(trim(collector_version)) > 0", name="ck_fundamental_collection_runs_version_nonempty"),
        sa.CheckConstraint("payload_hash IS NULL OR payload_hash ~ '^[0-9a-fA-F]{64}$'", name="ck_fundamental_collection_runs_hash"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_fundamental_collection_runs_provider_started", "fundamental_collection_runs", ["provider", "started_at"])

    op.create_table(
        "fundamental_collection_run_items",
        sa.Column("collection_run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("fundamental_entity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("observation_count", sa.Integer(), nullable=False),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('SUCCEEDED', 'FAILED', 'SKIPPED')", name="ck_fundamental_collection_run_items_status"),
        sa.CheckConstraint("observation_count >= 0", name="ck_fundamental_collection_run_items_count"),
        sa.ForeignKeyConstraint(["collection_run_id"], ["fundamental_collection_runs.id"], name="fk_fundamental_collection_run_items_run", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["fundamental_entity_id"], ["fundamental_entities.id"], name="fk_fundamental_collection_run_items_entity", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("collection_run_id", "fundamental_entity_id"),
    )
    op.create_index("ix_fundamental_collection_run_items_entity", "fundamental_collection_run_items", ["fundamental_entity_id"])

    op.create_table(
        "fundamental_observations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("fundamental_entity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("asset_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("source_type", sa.String(length=24), nullable=False),
        sa.Column("provider_dataset", sa.String(length=64), nullable=False),
        sa.Column("provider_record_id", sa.String(length=256), nullable=False),
        sa.Column("metric", sa.String(length=128), nullable=False),
        sa.Column("source_metric", sa.String(length=256), nullable=False),
        sa.Column("taxonomy", sa.String(length=128), nullable=True),
        sa.Column("xbrl_concept", sa.String(length=256), nullable=True),
        sa.Column("context_id", sa.String(length=256), nullable=True),
        sa.Column("value_numeric", sa.Numeric(precision=38, scale=12), nullable=True),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column("unit", sa.String(length=64), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("fiscal_period_start", sa.Date(), nullable=True),
        sa.Column("fiscal_period_end", sa.Date(), nullable=True),
        sa.Column("period_type", sa.String(length=16), nullable=False),
        sa.Column("form_type", sa.String(length=16), nullable=True),
        sa.Column("accession_number", sa.String(length=32), nullable=True),
        sa.Column("filed_at", sa.Date(), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pit_usable_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pit_mode", sa.String(length=16), nullable=False),
        sa.Column("pit_policy_version", sa.String(length=64), nullable=True),
        sa.Column("timestamp_precision", sa.String(length=16), nullable=False),
        sa.Column("availability_basis", sa.String(length=64), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("supersedes_id", sa.Integer(), nullable=True),
        sa.Column("source_payload_uri", sa.Text(), nullable=True),
        sa.Column("payload_hash", sa.String(length=64), nullable=True),
        sa.Column("normalization_version", sa.String(length=64), nullable=False),
        sa.Column("quality", sa.String(length=24), nullable=False),
        sa.Column("quality_reason", sa.Text(), nullable=True),
        sa.Column("collection_run_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("provider = lower(provider)", name="ck_fundamental_observations_provider_lowercase"),
        sa.CheckConstraint("source_type IN ('COMPANY_FACTS', 'FILING_XBRL', 'SHARADAR')", name="ck_fundamental_observations_source_type"),
        sa.CheckConstraint("(source_type IN ('COMPANY_FACTS', 'FILING_XBRL') AND provider = 'sec_edgar') OR (source_type = 'SHARADAR' AND provider IN ('sharadar', 'nasdaq_data_link'))", name="ck_fundamental_observations_source_provider"),
        sa.CheckConstraint("period_type IN ('INSTANT', 'DURATION', 'UNKNOWN')", name="ck_fundamental_observations_period_type"),
        sa.CheckConstraint("(value_numeric IS NOT NULL) <> (value_text IS NOT NULL)", name="ck_fundamental_observations_one_value_type"),
        sa.CheckConstraint("value_numeric IS NULL OR value_numeric::text NOT IN ('NaN', 'Infinity', '-Infinity')", name="ck_fundamental_observations_numeric_finite"),
        sa.CheckConstraint("fiscal_period_start IS NULL OR fiscal_period_end IS NULL OR fiscal_period_start <= fiscal_period_end", name="ck_fundamental_observations_period_order"),
        sa.CheckConstraint("period_type <> 'INSTANT' OR (fiscal_period_start IS NULL AND fiscal_period_end IS NOT NULL)", name="ck_fundamental_observations_instant_period"),
        sa.CheckConstraint("period_type <> 'DURATION' OR (fiscal_period_start IS NOT NULL AND fiscal_period_end IS NOT NULL)", name="ck_fundamental_observations_duration_period"),
        sa.CheckConstraint("revision > 0", name="ck_fundamental_observations_revision_positive"),
        sa.CheckConstraint("supersedes_id IS NULL OR supersedes_id <> id", name="ck_fundamental_observations_not_self_superseding"),
        sa.CheckConstraint("currency IS NULL OR length(currency) = 3", name="ck_fundamental_observations_currency_length"),
        sa.CheckConstraint("pit_mode IN ('HISTORICAL', 'OBSERVED')", name="ck_fundamental_observations_pit_mode"),
        sa.CheckConstraint("timestamp_precision IN ('UNKNOWN', 'DATE', 'SECOND')", name="ck_fundamental_observations_timestamp_precision"),
        sa.CheckConstraint("pit_usable_at IS NULL OR (pit_mode = 'HISTORICAL' AND pit_policy_version IS NOT NULL AND availability_basis IS NOT NULL)", name="ck_fundamental_observations_pit_policy_required"),
        sa.CheckConstraint("pit_mode <> 'OBSERVED' OR pit_usable_at IS NULL", name="ck_fundamental_observations_observed_no_historical_time"),
        sa.CheckConstraint("payload_hash IS NULL OR payload_hash ~ '^[0-9a-fA-F]{64}$'", name="ck_fundamental_observations_payload_hash"),
        sa.CheckConstraint("quality IN ('VALID', 'DEGRADED', 'AMBIGUOUS', 'INVALID', 'UNAVAILABLE', 'PENDING_REVIEW')", name="ck_fundamental_observations_quality"),
        sa.ForeignKeyConstraint(["fundamental_entity_id"], ["fundamental_entities.id"], name="fk_fundamental_observations_entity", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], name="fk_fundamental_observations_asset", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["supersedes_id"], ["fundamental_observations.id"], name="fk_fundamental_observations_supersedes", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["collection_run_id"], ["fundamental_collection_runs.id"], name="fk_fundamental_observations_collection_run", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["collection_run_id", "fundamental_entity_id"], ["fundamental_collection_run_items.collection_run_id", "fundamental_collection_run_items.fundamental_entity_id"], name="fk_fundamental_observations_collection_item", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_fundamental_observations_provider_record_revision", "fundamental_observations", ["provider", "provider_dataset", "provider_record_id", "revision"], unique=True)
    op.create_index("uq_fundamental_observations_supersedes", "fundamental_observations", ["supersedes_id"], unique=True, postgresql_where=sa.text("supersedes_id IS NOT NULL"))
    op.create_index("ix_fundamental_observations_entity_metric_period", "fundamental_observations", ["fundamental_entity_id", "metric", "fiscal_period_end"])
    op.create_index("ix_fundamental_observations_asset_available", "fundamental_observations", ["asset_id", "available_at"])
    op.create_index("ix_fundamental_observations_historical_pit", "fundamental_observations", ["fundamental_entity_id", "pit_usable_at"])

    op.create_table(
        "feature_run_fundamental_inputs",
        sa.Column("feature_run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("fundamental_observation_id", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.CheckConstraint("revision > 0", name="ck_feature_run_fundamental_inputs_revision_positive"),
        sa.ForeignKeyConstraint(["feature_run_id"], ["feature_runs.id"], name="fk_feature_run_fundamental_inputs_run", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["fundamental_observation_id"], ["fundamental_observations.id"], name="fk_feature_run_fundamental_inputs_observation", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("feature_run_id", "fundamental_observation_id"),
    )
    op.create_index("ix_feature_run_fundamental_inputs_observation", "feature_run_fundamental_inputs", ["fundamental_observation_id"])

    op.execute("""
        CREATE FUNCTION validate_fundamental_entity_asset() RETURNS trigger AS $$
        BEGIN
            PERFORM pg_advisory_xact_lock(hashtext(NEW.asset_id::text)::bigint);
            IF TG_OP = 'UPDATE' AND (
                NEW.fundamental_entity_id IS DISTINCT FROM OLD.fundamental_entity_id OR
                NEW.asset_id IS DISTINCT FROM OLD.asset_id OR
                NEW.valid_from IS DISTINCT FROM OLD.valid_from OR
                NEW.recorded_at IS DISTINCT FROM OLD.recorded_at OR
                NEW.mapping_source IS DISTINCT FROM OLD.mapping_source OR
                NEW.mapping_quality IS DISTINCT FROM OLD.mapping_quality OR
                OLD.valid_to IS NOT NULL OR NEW.valid_to IS NULL OR NEW.valid_to <= OLD.valid_from
            ) THEN
                RAISE EXCEPTION 'entity-asset mapping is immutable except for one valid_to closure';
            END IF;
            IF EXISTS (
                SELECT 1 FROM fundamental_entity_assets prior
                WHERE prior.asset_id = NEW.asset_id
                  AND NOT (prior.fundamental_entity_id = NEW.fundamental_entity_id
                           AND prior.asset_id = NEW.asset_id
                           AND prior.valid_from = NEW.valid_from)
                  AND (NEW.valid_to IS NULL OR prior.valid_from < NEW.valid_to)
                  AND (prior.valid_to IS NULL OR NEW.valid_from < prior.valid_to)
            ) THEN
                RAISE EXCEPTION 'asset has an overlapping or conflicting issuer mapping';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("CREATE TRIGGER trg_validate_fundamental_entity_asset BEFORE INSERT OR UPDATE ON fundamental_entity_assets FOR EACH ROW EXECUTE FUNCTION validate_fundamental_entity_asset()")

    op.execute("""
        CREATE FUNCTION validate_fundamental_collection_item() RETURNS trigger AS $$
        DECLARE run_provider text;
        DECLARE entity_provider text;
        BEGIN
            SELECT provider INTO run_provider FROM fundamental_collection_runs WHERE id = NEW.collection_run_id;
            SELECT provider INTO entity_provider FROM fundamental_entities WHERE id = NEW.fundamental_entity_id;
            IF run_provider IS NULL OR entity_provider IS NULL OR run_provider <> entity_provider THEN
                RAISE EXCEPTION 'collection run provider and entity provider must match';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("CREATE TRIGGER trg_validate_fundamental_collection_item BEFORE INSERT ON fundamental_collection_run_items FOR EACH ROW EXECUTE FUNCTION validate_fundamental_collection_item()")

    op.execute("""
        CREATE FUNCTION validate_fundamental_observation() RETURNS trigger AS $$
        DECLARE entity_provider text;
        DECLARE run_provider text;
        DECLARE prior fundamental_observations%ROWTYPE;
        DECLARE item_status text;
        BEGIN
            SELECT provider INTO entity_provider FROM fundamental_entities WHERE id = NEW.fundamental_entity_id;
            IF entity_provider IS NULL OR entity_provider <> NEW.provider THEN
                RAISE EXCEPTION 'observation provider must match its fundamental entity';
            END IF;
            IF NEW.collection_run_id IS NOT NULL THEN
                SELECT provider INTO run_provider FROM fundamental_collection_runs WHERE id = NEW.collection_run_id;
                SELECT status INTO item_status FROM fundamental_collection_run_items
                 WHERE collection_run_id = NEW.collection_run_id AND fundamental_entity_id = NEW.fundamental_entity_id;
                IF run_provider IS DISTINCT FROM NEW.provider OR item_status IS DISTINCT FROM 'SUCCEEDED' THEN
                    RAISE EXCEPTION 'observation requires a matching successful collection run item';
                END IF;
            END IF;
            IF NEW.revision = 1 THEN
                IF NEW.supersedes_id IS NOT NULL THEN
                    RAISE EXCEPTION 'first observation revision cannot supersede another row';
                END IF;
                RETURN NEW;
            END IF;
            IF NEW.supersedes_id IS NULL THEN
                RAISE EXCEPTION 'observation revisions after the first must supersede a prior row';
            END IF;
            SELECT * INTO prior FROM fundamental_observations WHERE id = NEW.supersedes_id FOR UPDATE;
            IF NOT FOUND THEN
                RAISE EXCEPTION 'superseded fundamental observation does not exist';
            END IF;
            IF prior.id = NEW.id OR prior.fundamental_entity_id IS DISTINCT FROM NEW.fundamental_entity_id
               OR prior.provider IS DISTINCT FROM NEW.provider
               OR prior.source_type IS DISTINCT FROM NEW.source_type
               OR prior.provider_dataset IS DISTINCT FROM NEW.provider_dataset
               OR prior.provider_record_id IS DISTINCT FROM NEW.provider_record_id
               OR prior.metric IS DISTINCT FROM NEW.metric
               OR prior.source_metric IS DISTINCT FROM NEW.source_metric
               OR prior.taxonomy IS DISTINCT FROM NEW.taxonomy
               OR prior.xbrl_concept IS DISTINCT FROM NEW.xbrl_concept
               OR prior.context_id IS DISTINCT FROM NEW.context_id
               OR prior.unit IS DISTINCT FROM NEW.unit
               OR prior.currency IS DISTINCT FROM NEW.currency
               OR prior.fiscal_period_start IS DISTINCT FROM NEW.fiscal_period_start
               OR prior.fiscal_period_end IS DISTINCT FROM NEW.fiscal_period_end
               OR prior.period_type IS DISTINCT FROM NEW.period_type THEN
                RAISE EXCEPTION 'supersedes_id points to a different fundamental fact identity';
            END IF;
            IF NEW.revision <> prior.revision + 1 OR NEW.available_at < prior.available_at THEN
                RAISE EXCEPTION 'revision must increment by one and cannot predate the prior observation';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("CREATE TRIGGER trg_validate_fundamental_observation BEFORE INSERT ON fundamental_observations FOR EACH ROW EXECUTE FUNCTION validate_fundamental_observation()")

    op.execute("""
        CREATE FUNCTION validate_feature_fundamental_input() RETURNS trigger AS $$
        DECLARE run_row feature_runs%ROWTYPE;
        DECLARE observation fundamental_observations%ROWTYPE;
        BEGIN
            SELECT * INTO run_row FROM feature_runs WHERE id = NEW.feature_run_id;
            SELECT * INTO observation FROM fundamental_observations WHERE id = NEW.fundamental_observation_id;
            IF run_row.id IS NULL OR observation.id IS NULL OR observation.revision <> NEW.revision THEN
                RAISE EXCEPTION 'feature input run, observation, or revision is invalid';
            END IF;
            IF observation.pit_mode = 'HISTORICAL' THEN
                IF observation.pit_usable_at IS NULL OR observation.pit_usable_at > run_row.data_cutoff_at THEN
                    RAISE EXCEPTION 'historical observation is not PIT-usable by feature cutoff';
                END IF;
            ELSIF observation.available_at > run_row.data_cutoff_at THEN
                RAISE EXCEPTION 'observed data was not acquired by feature cutoff';
            END IF;
            IF observation.asset_id IS NOT NULL AND observation.asset_id <> run_row.asset_id THEN
                RAISE EXCEPTION 'observation belongs to a different asset';
            END IF;
            IF observation.asset_id IS NULL AND NOT EXISTS (
                SELECT 1 FROM fundamental_entity_assets mapping
                WHERE mapping.fundamental_entity_id = observation.fundamental_entity_id
                  AND mapping.asset_id = run_row.asset_id
                  AND mapping.valid_from <= run_row.data_cutoff_at
                  AND (mapping.valid_to IS NULL OR run_row.data_cutoff_at < mapping.valid_to)
            ) THEN
                RAISE EXCEPTION 'issuer observation has no valid asset mapping at feature cutoff';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("CREATE TRIGGER trg_validate_feature_fundamental_input BEFORE INSERT ON feature_run_fundamental_inputs FOR EACH ROW EXECUTE FUNCTION validate_feature_fundamental_input()")

    op.execute("""
        CREATE FUNCTION prevent_fundamental_history_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'fundamental observations and run manifests are immutable';
        END;
        $$ LANGUAGE plpgsql
    """)
    for table in (
        "fundamental_collection_runs",
        "fundamental_collection_run_items",
        "fundamental_observations",
        "feature_run_fundamental_inputs",
    ):
        op.execute(
            f"CREATE TRIGGER trg_immutable_{table} BEFORE UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION prevent_fundamental_history_mutation()"
        )


def downgrade() -> None:
    raise RuntimeError(
        "Fundamental observations and collection history are immutable; "
        "this migration cannot be downgraded without deleting audit history."
    )

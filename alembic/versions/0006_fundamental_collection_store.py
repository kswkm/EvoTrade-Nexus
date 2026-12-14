"""Add immutable raw payload, collection attempt, and fact lineage records.

Revision ID: 0006_fundamental_collection_store
Revises: 0005_fundamental_sqlstates
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0006_collect_store"
down_revision = "0005_fundamental_sqlstates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "fundamental_payload_objects",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("payload_uri", sa.Text(), nullable=False),
        sa.Column("byte_length", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="ck_fundamental_payload_objects_sha256"),
        sa.CheckConstraint("byte_length >= 0", name="ck_fundamental_payload_objects_length"),
        sa.UniqueConstraint("sha256", name="uq_fundamental_payload_objects_sha256"),
        sa.UniqueConstraint("payload_uri", name="uq_fundamental_payload_objects_uri"),
    )
    op.create_table(
        "fundamental_payload_manifests",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("object_id", sa.Uuid(as_uuid=True), sa.ForeignKey("fundamental_payload_objects.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("dataset", sa.String(64), nullable=False),
        sa.Column("fundamental_entity_id", sa.Uuid(as_uuid=True), sa.ForeignKey("fundamental_entities.id", ondelete="RESTRICT")),
        sa.Column("provider_entity_id", sa.String(64)),
        sa.Column("accession_number", sa.String(32)),
        sa.Column("original_filename", sa.String(256), nullable=False),
        sa.Column("content_type", sa.String(128)),
        sa.Column("request_identifier", sa.Text(), nullable=False),
        sa.Column("idempotency_key", sa.String(128)),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("provider = lower(provider) AND length(trim(provider)) > 0", name="ck_fundamental_payload_manifests_provider"),
        sa.CheckConstraint("length(trim(dataset)) > 0 AND length(trim(original_filename)) > 0", name="ck_fundamental_payload_manifests_labels"),
        sa.CheckConstraint("length(trim(request_identifier)) > 0", name="ck_fundamental_payload_manifests_request"),
        sa.CheckConstraint("fundamental_entity_id IS NOT NULL OR provider_entity_id IS NOT NULL OR dataset IN ('company_tickers', 'submissions_index')", name="ck_fundamental_payload_manifests_subject"),
    )
    op.create_index("uq_fundamental_payload_manifest_idempotency", "fundamental_payload_manifests", ["provider", "dataset", "idempotency_key"], unique=True, postgresql_where=sa.text("idempotency_key IS NOT NULL"))
    op.create_index("ix_fundamental_payload_manifest_entity_time", "fundamental_payload_manifests", ["fundamental_entity_id", "retrieved_at"])
    op.create_table(
        "fundamental_collection_attempts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("dataset", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("scope", postgresql.JSONB(), nullable=False),
        sa.Column("scope_hash", sa.String(64), nullable=False),
        sa.Column("collector_version", sa.String(64), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("provider = lower(provider) AND length(trim(provider)) > 0", name="ck_fundamental_collection_attempts_provider"),
        sa.CheckConstraint("length(trim(dataset)) > 0 AND length(trim(idempotency_key)) > 0", name="ck_fundamental_collection_attempts_identity"),
        sa.CheckConstraint("scope_hash ~ '^[0-9a-f]{64}$'", name="ck_fundamental_collection_attempts_scope_hash"),
        sa.UniqueConstraint("provider", "dataset", "idempotency_key", name="uq_fundamental_collection_attempts_idempotency"),
    )
    op.create_table(
        "fundamental_collection_attempt_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("attempt_id", sa.Uuid(as_uuid=True), sa.ForeignKey("fundamental_collection_attempts.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("event_key", sa.String(128), nullable=False),
        sa.Column("event_no", sa.BigInteger(), nullable=False),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("fundamental_entity_id", sa.Uuid(as_uuid=True), sa.ForeignKey("fundamental_entities.id", ondelete="RESTRICT")),
        sa.Column("attempt_number", sa.Integer()),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("error_type", sa.String(128)),
        sa.Column("error_summary", sa.Text()),
        sa.Column("checkpoint", postgresql.JSONB()),
        sa.Column("collection_run_id", sa.Uuid(as_uuid=True), sa.ForeignKey("fundamental_collection_runs.id", ondelete="RESTRICT")),
        sa.Column("payload_manifest_id", sa.Uuid(as_uuid=True), sa.ForeignKey("fundamental_payload_manifests.id", ondelete="RESTRICT")),
        sa.Column("event_hash", sa.String(64), nullable=False),
        sa.CheckConstraint("event_no > 0", name="ck_fundamental_collection_attempt_events_no"),
        sa.CheckConstraint("attempt_number IS NULL OR attempt_number > 0", name="ck_fundamental_collection_attempt_events_attempt_number"),
        sa.CheckConstraint("event_hash ~ '^[0-9a-f]{64}$'", name="ck_fundamental_collection_attempt_events_hash"),
        sa.CheckConstraint("event_type IN ('STARTED','RESUMED','ENTITY_STARTED','ENTITY_RETRY','ENTITY_SUCCEEDED','ENTITY_FAILED','ENTITY_SKIPPED','INTERRUPTED','COMPLETED','FAILED','CANCELLED')", name="ck_fundamental_collection_attempt_events_type"),
        sa.UniqueConstraint("attempt_id", "event_key", name="uq_fundamental_collection_attempt_event_key"),
        sa.UniqueConstraint("attempt_id", "event_no", name="uq_fundamental_collection_attempt_event_no"),
    )
    op.create_index("ix_fundamental_collection_attempt_event_entity", "fundamental_collection_attempt_events", ["fundamental_entity_id", "attempt_id", "event_no"])
    op.create_table(
        "fundamental_collection_run_payloads",
        sa.Column("collection_run_id", sa.Uuid(as_uuid=True), sa.ForeignKey("fundamental_collection_runs.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("payload_manifest_id", sa.Uuid(as_uuid=True), sa.ForeignKey("fundamental_payload_manifests.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("role", sa.String(32), primary_key=True),
        sa.CheckConstraint("length(trim(role)) > 0", name="ck_fundamental_collection_run_payload_role"),
    )
    op.create_table(
        "fundamental_observation_payloads",
        sa.Column("observation_id", sa.Integer(), sa.ForeignKey("fundamental_observations.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("payload_manifest_id", sa.Uuid(as_uuid=True), sa.ForeignKey("fundamental_payload_manifests.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("role", sa.String(32), primary_key=True),
        sa.CheckConstraint("length(trim(role)) > 0", name="ck_fundamental_observation_payload_role"),
    )
    op.create_table(
        "fundamental_collection_run_observations",
        sa.Column("collection_run_id", sa.Uuid(as_uuid=True), sa.ForeignKey("fundamental_collection_runs.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("observation_id", sa.Integer(), sa.ForeignKey("fundamental_observations.id", ondelete="RESTRICT"), primary_key=True),
    )
    op.create_table(
        "fundamental_observation_lineage",
        sa.Column("observation_id", sa.Integer(), sa.ForeignKey("fundamental_observations.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("logical_fact_id", sa.String(64), nullable=False),
        sa.Column("logical_revision", sa.Integer()),
        sa.Column("identity_version", sa.String(32), nullable=False),
        sa.Column("identity_payload", postgresql.JSONB(), nullable=False),
        sa.Column("supersedes_observation_id", sa.Integer(), sa.ForeignKey("fundamental_observations.id", ondelete="RESTRICT"), unique=True),
        sa.CheckConstraint("logical_fact_id ~ '^[0-9a-f]{64}$'", name="ck_fundamental_observation_lineage_hash"),
        sa.CheckConstraint("logical_revision IS NULL OR logical_revision > 0", name="ck_fundamental_observation_lineage_revision"),
        sa.CheckConstraint("supersedes_observation_id IS NULL OR supersedes_observation_id <> observation_id", name="ck_fundamental_observation_lineage_not_self"),
    )
    op.create_index("uq_fundamental_observation_lineage_revision", "fundamental_observation_lineage", ["logical_fact_id", "logical_revision"], unique=True, postgresql_where=sa.text("logical_revision IS NOT NULL"))

    op.execute("""
      CREATE FUNCTION reject_fundamental_store_mutation() RETURNS trigger AS $$
      BEGIN RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_store_append_only', MESSAGE='fundamental collection store is append-only'; END;
      $$ LANGUAGE plpgsql
    """)
    for table in ("fundamental_payload_objects", "fundamental_payload_manifests", "fundamental_collection_attempts", "fundamental_collection_attempt_events", "fundamental_collection_run_payloads", "fundamental_observation_payloads", "fundamental_collection_run_observations", "fundamental_observation_lineage"):
        op.execute(f"CREATE TRIGGER trg_immutable_{table} BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION reject_fundamental_store_mutation()")

    op.execute("""
      CREATE FUNCTION validate_fundamental_attempt_event() RETURNS trigger AS $$
      DECLARE latest_no bigint; DECLARE latest_type text; DECLARE last_entity_type text; DECLARE last_entity_attempt integer;
      BEGIN
        PERFORM 1 FROM fundamental_collection_attempts WHERE id=NEW.attempt_id FOR UPDATE;
        SELECT max(event_no) INTO latest_no FROM fundamental_collection_attempt_events WHERE attempt_id=NEW.attempt_id;
        IF NEW.event_no <> COALESCE(latest_no,0)+1 THEN
          RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_attempt_event_sequence', MESSAGE='attempt event sequence must be contiguous';
        END IF;
        SELECT event_type INTO latest_type FROM fundamental_collection_attempt_events WHERE attempt_id=NEW.attempt_id ORDER BY event_no DESC LIMIT 1;
        IF latest_type IN ('COMPLETED','FAILED','CANCELLED') THEN
          RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_attempt_terminal', MESSAGE='terminal collection attempt cannot accept further events';
        END IF;
        IF latest_no IS NULL AND NEW.event_type <> 'STARTED' THEN
          RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_attempt_start', MESSAGE='first collection attempt event must be STARTED';
        END IF;
        IF NEW.event_type IN ('ENTITY_STARTED','ENTITY_RETRY','ENTITY_SUCCEEDED','ENTITY_FAILED','ENTITY_SKIPPED') AND NEW.fundamental_entity_id IS NULL THEN
          RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_attempt_entity', MESSAGE='entity event requires an entity id';
        END IF;
        IF NEW.event_type IN ('ENTITY_SUCCEEDED','ENTITY_FAILED','ENTITY_SKIPPED') THEN
          SELECT event_type,attempt_number INTO last_entity_type,last_entity_attempt FROM fundamental_collection_attempt_events
           WHERE attempt_id=NEW.attempt_id AND fundamental_entity_id=NEW.fundamental_entity_id
           ORDER BY event_no DESC LIMIT 1;
          IF last_entity_type NOT IN ('ENTITY_STARTED','ENTITY_RETRY') OR last_entity_attempt IS DISTINCT FROM NEW.attempt_number THEN
            RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_attempt_entity_state', MESSAGE='entity outcome requires matching active attempt';
          END IF;
        END IF;
        IF NEW.event_type='ENTITY_STARTED' AND EXISTS (
          SELECT 1 FROM fundamental_collection_attempt_events WHERE attempt_id=NEW.attempt_id
            AND fundamental_entity_id=NEW.fundamental_entity_id AND event_type IN ('ENTITY_STARTED','ENTITY_RETRY')
            AND attempt_number >= NEW.attempt_number
        ) THEN
          RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_attempt_entity_start', MESSAGE='entity attempt number must increase';
        END IF;
        IF NEW.event_type='ENTITY_RETRY' THEN
          SELECT event_type,attempt_number INTO last_entity_type,last_entity_attempt FROM fundamental_collection_attempt_events
            WHERE attempt_id=NEW.attempt_id AND fundamental_entity_id=NEW.fundamental_entity_id
            ORDER BY event_no DESC LIMIT 1;
          IF last_entity_type NOT IN ('ENTITY_FAILED','INTERRUPTED') OR NEW.attempt_number IS DISTINCT FROM last_entity_attempt+1 THEN
            RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_attempt_entity_retry', MESSAGE='retry must follow failure or interruption and increment attempt number';
          END IF;
        END IF;
        IF NEW.event_type IN ('COMPLETED','FAILED','CANCELLED') AND EXISTS (
          SELECT 1 FROM (
            SELECT DISTINCT ON (fundamental_entity_id) event_type
            FROM fundamental_collection_attempt_events WHERE attempt_id=NEW.attempt_id AND fundamental_entity_id IS NOT NULL
            ORDER BY fundamental_entity_id,event_no DESC
          ) states WHERE states.event_type IN ('ENTITY_STARTED','ENTITY_RETRY')
        ) THEN
          RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_attempt_no_active_entity', MESSAGE='attempt cannot terminate while an entity is active';
        END IF;
        RETURN NEW;
      END;
      $$ LANGUAGE plpgsql
    """)
    op.execute("CREATE TRIGGER trg_validate_fundamental_attempt_event BEFORE INSERT ON fundamental_collection_attempt_events FOR EACH ROW EXECUTE FUNCTION validate_fundamental_attempt_event()")

    op.execute("""
      CREATE FUNCTION validate_fundamental_observation_lineage() RETURNS trigger AS $$
      DECLARE prior fundamental_observation_lineage%ROWTYPE;
      DECLARE current_observation fundamental_observations%ROWTYPE;
      DECLARE prior_observation fundamental_observations%ROWTYPE;
      BEGIN
        SELECT * INTO current_observation FROM fundamental_observations WHERE id=NEW.observation_id;
        IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='23503', CONSTRAINT='fk_fundamental_observation_lineage_observation', MESSAGE='lineage observation missing'; END IF;
        IF NEW.supersedes_observation_id IS NULL THEN
          IF NEW.logical_revision IS NOT NULL AND NEW.logical_revision <> 1 THEN
            RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_lineage_first_revision', MESSAGE='first logical revision must be 1';
          END IF;
          RETURN NEW;
        END IF;
        SELECT * INTO prior FROM fundamental_observation_lineage WHERE observation_id=NEW.supersedes_observation_id FOR UPDATE;
        SELECT * INTO prior_observation FROM fundamental_observations WHERE id=NEW.supersedes_observation_id;
        IF NOT FOUND OR prior.logical_fact_id IS DISTINCT FROM NEW.logical_fact_id OR NEW.logical_revision IS DISTINCT FROM prior.logical_revision+1
           OR current_observation.fundamental_entity_id IS DISTINCT FROM prior_observation.fundamental_entity_id
           OR current_observation.provider IS DISTINCT FROM prior_observation.provider
           OR current_observation.provider_dataset IS DISTINCT FROM prior_observation.provider_dataset
           OR NEW.identity_payload IS DISTINCT FROM prior.identity_payload THEN
          RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_lineage_successor', MESSAGE='logical supersedes relationship is inconsistent';
        END IF;
        RETURN NEW;
      END;
      $$ LANGUAGE plpgsql
    """)
    op.execute("CREATE TRIGGER trg_validate_fundamental_observation_lineage BEFORE INSERT ON fundamental_observation_lineage FOR EACH ROW EXECUTE FUNCTION validate_fundamental_observation_lineage()")

    op.execute("""
      CREATE FUNCTION validate_fundamental_run_observation() RETURNS trigger AS $$
      DECLARE obs_entity uuid; DECLARE item_status text;
      BEGIN
        SELECT fundamental_entity_id INTO obs_entity FROM fundamental_observations WHERE id=NEW.observation_id;
        SELECT status INTO item_status FROM fundamental_collection_run_items
          WHERE collection_run_id=NEW.collection_run_id AND fundamental_entity_id=obs_entity;
        IF item_status IS DISTINCT FROM 'SUCCEEDED' THEN
          RAISE EXCEPTION USING ERRCODE='23514', CONSTRAINT='ck_fundamental_run_observation_item', MESSAGE='run observation requires matching successful entity item';
        END IF;
        RETURN NEW;
      END;
      $$ LANGUAGE plpgsql
    """)
    op.execute("CREATE TRIGGER trg_validate_fundamental_run_observation BEFORE INSERT ON fundamental_collection_run_observations FOR EACH ROW EXECUTE FUNCTION validate_fundamental_run_observation()")


def downgrade() -> None:
    raise RuntimeError("Fundamental acquisition history is append-only and is not removed by downgrade.")

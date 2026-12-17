import uuid

from sqlalchemy import (
    Boolean,
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy import Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MarketBarRecord(Base):
    __tablename__ = "market_bars"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    timestamp: Mapped[str] = mapped_column(String(32), index=True)
    open: Mapped[float] = mapped_column(Float, default=0.0)
    high: Mapped[float] = mapped_column(Float, default=0.0)
    low: Mapped[float] = mapped_column(Float, default=0.0)
    close: Mapped[float] = mapped_column(Float, default=0.0)
    volume: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(32), default="alpaca")
    asset_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("assets.id", ondelete="RESTRICT"), nullable=True)
    timeframe: Mapped[str | None] = mapped_column(String(16), nullable=True)
    bar_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    feed: Mapped[str | None] = mapped_column(String(32), nullable=True)
    adjustment_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    supersedes_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("market_bars.id", ondelete="RESTRICT"), nullable=True)
    available_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    collected_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("revision IS NULL OR revision > 0", name="ck_market_bars_revision_positive"),
        CheckConstraint(
            "asset_id IS NULL OR (timeframe IS NOT NULL AND bar_at IS NOT NULL AND feed IS NOT NULL "
            "AND adjustment_type IS NOT NULL AND revision IS NOT NULL AND available_at IS NOT NULL "
            "AND collected_at IS NOT NULL)",
            name="ck_market_bars_pit_metadata_complete",
        ),
        Index(
            "uq_market_bars_revision_key",
            "asset_id", "timeframe", "feed", "adjustment_type", "bar_at", "revision",
            unique=True,
            postgresql_where=text(
                "asset_id IS NOT NULL AND timeframe IS NOT NULL AND feed IS NOT NULL "
                "AND adjustment_type IS NOT NULL AND bar_at IS NOT NULL AND revision IS NOT NULL"
            ),
        ),
        Index(
            "uq_market_bars_supersedes",
            "supersedes_id",
            unique=True,
            postgresql_where=text("supersedes_id IS NOT NULL"),
        ),
        Index("ix_market_bars_pit", "asset_id", "timeframe", "feed", "adjustment_type", "bar_at", "available_at"),
    )


class AssetRecord(Base):
    __tablename__ = "assets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    asset_type: Mapped[str | None] = mapped_column(String(8), nullable=True)
    exchange: Mapped[str | None] = mapped_column(String(32), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    first_seen_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    last_updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("asset_type IS NULL OR asset_type IN ('STOCK', 'ETF', 'REIT')", name="ck_assets_asset_type"),
        CheckConstraint("currency IS NULL OR length(currency) = 3", name="ck_assets_currency_length"),
    )


class AssetIdentifierRecord(Base):
    __tablename__ = "asset_identifiers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_asset_id: Mapped[str] = mapped_column(String(128), nullable=False)
    recorded_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)

    __table_args__ = (
        Index("uq_asset_identifiers_provider_id", "provider", "provider_asset_id", unique=True),
        Index("ix_asset_identifiers_asset", "asset_id"),
    )


class AssetTickerHistoryRecord(Base):
    __tablename__ = "asset_ticker_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_identifier_id: Mapped[int] = mapped_column(Integer, ForeignKey("asset_identifiers.id", ondelete="RESTRICT"), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    valid_from: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_to: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recorded_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("valid_to IS NULL OR valid_to > valid_from", name="ck_asset_ticker_history_valid_range"),
        Index(
            "uq_asset_ticker_history_current_symbol",
            "provider", "exchange", "symbol", unique=True,
            postgresql_where=text("valid_to IS NULL"),
        ),
        Index("ix_asset_ticker_history_identity_period", "asset_identifier_id", "valid_from", "valid_to"),
    )


class AccountRecord(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    cash: Mapped[float] = mapped_column(Float, default=0.0)
    equity: Mapped[float] = mapped_column(Float, default=0.0)
    emergency_stop: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="active")


class PositionRecord(Base):
    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[str] = mapped_column(String(64), index=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    average_cost: Mapped[float] = mapped_column(Float, default=0.0)
    market_value: Mapped[float] = mapped_column(Float, default=0.0)


class OrderRecord(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    side: Mapped[str] = mapped_column(String(8), default="buy")
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    order_value: Mapped[float] = mapped_column(Float, default=0.0)
    strategy_version: Mapped[str] = mapped_column(String(32), default="v1")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class StrategyDecisionRecord(Base):
    __tablename__ = "strategy_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    strategy_name: Mapped[str] = mapped_column(String(64))
    direction: Mapped[str] = mapped_column(String(16))
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    rationale: Mapped[str] = mapped_column(Text)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)


class StrategyVersionRecord(Base):
    __tablename__ = "strategy_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    strategy_name: Mapped[str] = mapped_column(String(64), index=True)
    version: Mapped[str] = mapped_column(String(32), default="v1")
    summary: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="candidate")
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    backtest_return: Mapped[float] = mapped_column(Float, default=0.0)
    walkforward_return: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[str] = mapped_column(String(32), default="2026-01-01T00:00:00Z")


class TradeRecordDB(Base):
    __tablename__ = "trade_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    side: Mapped[str] = mapped_column(String(8), default="buy")
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    price: Mapped[float] = mapped_column(Float, default=0.0)
    strategy_version: Mapped[str] = mapped_column(String(32), default="v1")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    timestamp: Mapped[str] = mapped_column(String(32), default="2026-01-01T00:00:00Z")


class ExperimentRecord(Base):
    __tablename__ = "experiments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    experiment_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    strategy_name: Mapped[str] = mapped_column(String(64), index=True)
    hypothesis: Mapped[str] = mapped_column(Text, default="")
    baseline_return: Mapped[float] = mapped_column(Float, default=0.0)
    candidate_return: Mapped[float] = mapped_column(Float, default=0.0)
    winner: Mapped[str] = mapped_column(String(32), default="baseline")
    status: Mapped[str] = mapped_column(String(32), default="rejected")


class FeatureDefinitionRecord(Base):
    __tablename__ = "feature_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    feature_key: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    formula: Mapped[str] = mapped_column(Text, nullable=False)
    lookback: Mapped[dict] = mapped_column(JSON, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    annualization_factor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("version > 0", name="ck_feature_definitions_version_positive"),
        CheckConstraint("annualization_factor IS NULL OR annualization_factor > 0", name="ck_feature_definitions_annualization_positive"),
        Index("uq_feature_definitions_key_version", "feature_key", "version", unique=True),
    )


class FeatureRunRecord(Base):
    __tablename__ = "feature_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False)
    registry_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("registry_snapshots.id", name="fk_feature_runs_registry_snapshot", ondelete="RESTRICT"), nullable=True)
    replay_of_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("feature_runs.id", name="fk_feature_runs_replay_of_run", ondelete="RESTRICT"), nullable=True)
    data_cutoff_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False)
    feed: Mapped[str] = mapped_column(String(32), nullable=False)
    adjustment_type: Mapped[str] = mapped_column(String(32), nullable=False)
    code_version: Mapped[str] = mapped_column(String(64), nullable=False)
    calendar_version: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("status IN ('SUCCEEDED', 'PARTIAL', 'FAILED')", name="ck_feature_runs_status"),
        CheckConstraint("completed_at >= started_at", name="ck_feature_runs_time_order"),
        CheckConstraint("replay_of_run_id IS NULL OR replay_of_run_id <> id", name="ck_feature_runs_not_self_replay"),
        Index("ix_feature_runs_asset_cutoff", "asset_id", "data_cutoff_at"),
        UniqueConstraint("id", "registry_snapshot_id", name="uq_feature_runs_id_registry_snapshot"),
    )


class AssetFeatureRecord(Base):
    __tablename__ = "asset_features"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    feature_run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("feature_runs.id", ondelete="RESTRICT"), nullable=False)
    feature_definition_id: Mapped[int] = mapped_column(Integer, ForeignKey("feature_definitions.id", ondelete="RESTRICT"), nullable=False)
    value: Mapped[object | None] = mapped_column(Numeric(24, 12), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    quality: Mapped[str] = mapped_column(String(24), nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    observation_start_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    observation_end_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data_cutoff_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    calculated_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint("status IN ('CALCULATED', 'INSUFFICIENT_DATA', 'INVALID_DATA', 'DATA_GAP', 'FAILED')", name="ck_asset_features_status"),
        CheckConstraint("quality IN ('VALID', 'DEGRADED', 'INVALID', 'UNAVAILABLE')", name="ck_asset_features_quality"),
        CheckConstraint("(status = 'CALCULATED' AND value IS NOT NULL AND quality = 'VALID' AND reason IS NULL) OR (status <> 'CALCULATED' AND value IS NULL)", name="ck_asset_features_value_matches_status"),
        Index("uq_asset_features_run_definition", "feature_run_id", "feature_definition_id", unique=True),
        Index("ix_asset_features_definition_cutoff", "feature_definition_id", "data_cutoff_at"),
        UniqueConstraint("id", "feature_run_id", name="uq_asset_features_id_run"),
    )


class FeatureRunInputRecord(Base):
    __tablename__ = "feature_run_inputs"

    feature_run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("feature_runs.id", ondelete="RESTRICT"), primary_key=True)
    market_bar_id: Mapped[int] = mapped_column(Integer, ForeignKey("market_bars.id", ondelete="RESTRICT"), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        CheckConstraint("revision > 0", name="ck_feature_run_inputs_revision_positive"),
        Index("ix_feature_run_inputs_market_bar", "market_bar_id"),
    )


class FundamentalEntityRecord(Base):
    __tablename__ = "fundamental_entities"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(24), nullable=False)
    legal_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("provider = lower(provider)", name="ck_fundamental_entities_provider_lowercase"),
        CheckConstraint("length(trim(provider)) > 0", name="ck_fundamental_entities_provider_nonempty"),
        CheckConstraint("length(trim(provider_entity_id)) > 0", name="ck_fundamental_entities_provider_id_nonempty"),
        CheckConstraint("entity_type IN ('ISSUER', 'COMPANY', 'FUND', 'OTHER')", name="ck_fundamental_entities_type"),
        CheckConstraint("provider <> 'sec_edgar' OR provider_entity_id ~ '^[0-9]{10}$'", name="ck_fundamental_entities_sec_cik_format"),
        Index("uq_fundamental_entities_provider_id", "provider", "provider_entity_id", unique=True),
    )


class FundamentalEntityAssetRecord(Base):
    __tablename__ = "fundamental_entity_assets"

    fundamental_entity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_entities.id", ondelete="RESTRICT"), primary_key=True)
    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("assets.id", ondelete="RESTRICT"), primary_key=True)
    valid_from: Mapped[object] = mapped_column(DateTime(timezone=True), primary_key=True)
    valid_to: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recorded_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    mapping_source: Mapped[str] = mapped_column(String(128), nullable=False)
    mapping_quality: Mapped[str] = mapped_column(String(24), nullable=False)

    __table_args__ = (
        CheckConstraint("valid_to IS NULL OR valid_to > valid_from", name="ck_fundamental_entity_assets_valid_range"),
        CheckConstraint("length(trim(mapping_source)) > 0", name="ck_fundamental_entity_assets_source_nonempty"),
        CheckConstraint("mapping_quality IN ('VERIFIED', 'REVIEWED')", name="ck_fundamental_entity_assets_quality"),
        Index("ix_fundamental_entity_assets_asset_period", "asset_id", "valid_from", "valid_to"),
    )


class FundamentalCollectionRunRecord(Base):
    __tablename__ = "fundamental_collection_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    started_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    scope: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    collector_version: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("provider = lower(provider)", name="ck_fundamental_collection_runs_provider_lowercase"),
        CheckConstraint("length(trim(provider)) > 0", name="ck_fundamental_collection_runs_provider_nonempty"),
        CheckConstraint("completed_at >= started_at", name="ck_fundamental_collection_runs_time_order"),
        CheckConstraint("status IN ('SUCCEEDED', 'PARTIAL', 'FAILED')", name="ck_fundamental_collection_runs_status"),
        CheckConstraint("length(trim(collector_version)) > 0", name="ck_fundamental_collection_runs_version_nonempty"),
        CheckConstraint("payload_hash IS NULL OR payload_hash ~ '^[0-9a-fA-F]{64}$'", name="ck_fundamental_collection_runs_hash"),
        Index("ix_fundamental_collection_runs_provider_started", "provider", "started_at"),
    )


class FundamentalCollectionRunItemRecord(Base):
    __tablename__ = "fundamental_collection_run_items"

    collection_run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_collection_runs.id", ondelete="RESTRICT"), primary_key=True)
    fundamental_entity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_entities.id", ondelete="RESTRICT"), primary_key=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    observation_count: Mapped[int] = mapped_column(Integer, nullable=False)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempted_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("status IN ('SUCCEEDED', 'FAILED', 'SKIPPED')", name="ck_fundamental_collection_run_items_status"),
        CheckConstraint("observation_count >= 0", name="ck_fundamental_collection_run_items_count"),
        Index("ix_fundamental_collection_run_items_entity", "fundamental_entity_id"),
    )


class FundamentalObservationRecord(Base):
    __tablename__ = "fundamental_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fundamental_entity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_entities.id", ondelete="RESTRICT"), nullable=False)
    asset_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("assets.id", ondelete="RESTRICT"), nullable=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    source_type: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_dataset: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_record_id: Mapped[str] = mapped_column(String(256), nullable=False)
    metric: Mapped[str] = mapped_column(String(128), nullable=False)
    source_metric: Mapped[str] = mapped_column(String(256), nullable=False)
    taxonomy: Mapped[str | None] = mapped_column(String(128), nullable=True)
    xbrl_concept: Mapped[str | None] = mapped_column(String(256), nullable=True)
    context_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    value_numeric: Mapped[object | None] = mapped_column(Numeric(38, 12), nullable=True)
    value_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    fiscal_period_start: Mapped[object | None] = mapped_column(Date, nullable=True)
    fiscal_period_end: Mapped[object | None] = mapped_column(Date, nullable=True)
    period_type: Mapped[str] = mapped_column(String(16), nullable=False)
    form_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    accession_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    filed_at: Mapped[object | None] = mapped_column(Date, nullable=True)
    accepted_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    available_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    pit_usable_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pit_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    pit_policy_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    timestamp_precision: Mapped[str] = mapped_column(String(16), nullable=False)
    availability_basis: Mapped[str | None] = mapped_column(String(64), nullable=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    supersedes_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("fundamental_observations.id", ondelete="RESTRICT"), nullable=True)
    source_payload_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    normalization_version: Mapped[str] = mapped_column(String(64), nullable=False)
    quality: Mapped[str] = mapped_column(String(24), nullable=False)
    quality_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    collection_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_collection_runs.id", ondelete="RESTRICT"), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("provider = lower(provider)", name="ck_fundamental_observations_provider_lowercase"),
        CheckConstraint("source_type IN ('COMPANY_FACTS', 'FILING_XBRL', 'SHARADAR')", name="ck_fundamental_observations_source_type"),
        CheckConstraint("(source_type IN ('COMPANY_FACTS', 'FILING_XBRL') AND provider = 'sec_edgar') OR (source_type = 'SHARADAR' AND provider IN ('sharadar', 'nasdaq_data_link'))", name="ck_fundamental_observations_source_provider"),
        CheckConstraint("period_type IN ('INSTANT', 'DURATION', 'UNKNOWN')", name="ck_fundamental_observations_period_type"),
        CheckConstraint("(value_numeric IS NOT NULL) <> (value_text IS NOT NULL)", name="ck_fundamental_observations_one_value_type"),
        CheckConstraint("value_numeric IS NULL OR value_numeric::text NOT IN ('NaN', 'Infinity', '-Infinity')", name="ck_fundamental_observations_numeric_finite"),
        CheckConstraint("fiscal_period_start IS NULL OR fiscal_period_end IS NULL OR fiscal_period_start <= fiscal_period_end", name="ck_fundamental_observations_period_order"),
        CheckConstraint("period_type <> 'INSTANT' OR (fiscal_period_start IS NULL AND fiscal_period_end IS NOT NULL)", name="ck_fundamental_observations_instant_period"),
        CheckConstraint("period_type <> 'DURATION' OR (fiscal_period_start IS NOT NULL AND fiscal_period_end IS NOT NULL)", name="ck_fundamental_observations_duration_period"),
        CheckConstraint("revision > 0", name="ck_fundamental_observations_revision_positive"),
        CheckConstraint("supersedes_id IS NULL OR supersedes_id <> id", name="ck_fundamental_observations_not_self_superseding"),
        CheckConstraint("currency IS NULL OR length(currency) = 3", name="ck_fundamental_observations_currency_length"),
        CheckConstraint("pit_mode IN ('HISTORICAL', 'OBSERVED')", name="ck_fundamental_observations_pit_mode"),
        CheckConstraint("timestamp_precision IN ('UNKNOWN', 'DATE', 'SECOND')", name="ck_fundamental_observations_timestamp_precision"),
        CheckConstraint("pit_usable_at IS NULL OR (pit_mode = 'HISTORICAL' AND pit_policy_version IS NOT NULL AND availability_basis IS NOT NULL)", name="ck_fundamental_observations_pit_policy_required"),
        CheckConstraint("pit_mode <> 'OBSERVED' OR pit_usable_at IS NULL", name="ck_fundamental_observations_observed_no_historical_time"),
        CheckConstraint("payload_hash IS NULL OR payload_hash ~ '^[0-9a-fA-F]{64}$'", name="ck_fundamental_observations_payload_hash"),
        CheckConstraint("quality IN ('VALID', 'DEGRADED', 'AMBIGUOUS', 'INVALID', 'UNAVAILABLE', 'PENDING_REVIEW')", name="ck_fundamental_observations_quality"),
        ForeignKeyConstraint(["collection_run_id", "fundamental_entity_id"], ["fundamental_collection_run_items.collection_run_id", "fundamental_collection_run_items.fundamental_entity_id"], name="fk_fundamental_observations_collection_item", ondelete="RESTRICT"),
        UniqueConstraint("id", "revision", name="uq_fundamental_observations_id_revision"),
        Index("uq_fundamental_observations_provider_record_revision", "provider", "provider_dataset", "provider_record_id", "revision", unique=True),
        Index("uq_fundamental_observations_supersedes", "supersedes_id", unique=True, postgresql_where=text("supersedes_id IS NOT NULL")),
        Index("ix_fundamental_observations_entity_metric_period", "fundamental_entity_id", "metric", "fiscal_period_end"),
        Index("ix_fundamental_observations_asset_available", "asset_id", "available_at"),
        Index("ix_fundamental_observations_historical_pit", "fundamental_entity_id", "pit_usable_at"),
    )


class FeatureRunFundamentalInputRecord(Base):
    __tablename__ = "feature_run_fundamental_inputs"

    feature_run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("feature_runs.id", ondelete="RESTRICT"), primary_key=True)
    fundamental_observation_id: Mapped[int] = mapped_column(Integer, ForeignKey("fundamental_observations.id", ondelete="RESTRICT"), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        CheckConstraint("revision > 0", name="ck_feature_run_fundamental_inputs_revision_positive"),
        UniqueConstraint("feature_run_id", "fundamental_observation_id", "revision", name="uq_feature_run_fundamental_inputs_revision"),
        Index("ix_feature_run_fundamental_inputs_observation", "fundamental_observation_id"),
    )


class FundamentalPayloadObjectRecord(Base):
    __tablename__ = "fundamental_payload_objects"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_uri: Mapped[str] = mapped_column(Text, nullable=False)
    byte_length: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="ck_fundamental_payload_objects_sha256"),
        CheckConstraint("byte_length >= 0", name="ck_fundamental_payload_objects_length"),
        UniqueConstraint("sha256", name="uq_fundamental_payload_objects_sha256"),
        UniqueConstraint("payload_uri", name="uq_fundamental_payload_objects_uri"),
    )


class FundamentalPayloadManifestRecord(Base):
    __tablename__ = "fundamental_payload_manifests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    object_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_payload_objects.id", ondelete="RESTRICT"), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    dataset: Mapped[str] = mapped_column(String(64), nullable=False)
    fundamental_entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_entities.id", ondelete="RESTRICT"), nullable=True)
    provider_entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    accession_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(256), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    request_identifier: Mapped[str] = mapped_column(Text, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    retrieved_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("provider = lower(provider) AND length(trim(provider)) > 0", name="ck_fundamental_payload_manifests_provider"),
        CheckConstraint("length(trim(dataset)) > 0 AND length(trim(original_filename)) > 0", name="ck_fundamental_payload_manifests_labels"),
        CheckConstraint("length(trim(request_identifier)) > 0", name="ck_fundamental_payload_manifests_request"),
        CheckConstraint("fundamental_entity_id IS NOT NULL OR provider_entity_id IS NOT NULL OR dataset IN ('company_tickers', 'submissions_index')", name="ck_fundamental_payload_manifests_subject"),
        Index("uq_fundamental_payload_manifest_idempotency", "provider", "dataset", "idempotency_key", unique=True, postgresql_where=text("idempotency_key IS NOT NULL")),
        Index("ix_fundamental_payload_manifest_entity_time", "fundamental_entity_id", "retrieved_at"),
    )


class FundamentalCollectionAttemptRecord(Base):
    __tablename__ = "fundamental_collection_attempts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    dataset: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    scope: Mapped[dict] = mapped_column(JSONB, nullable=False)
    scope_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    collector_version: Mapped[str] = mapped_column(String(64), nullable=False)
    started_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("provider = lower(provider) AND length(trim(provider)) > 0", name="ck_fundamental_collection_attempts_provider"),
        CheckConstraint("length(trim(dataset)) > 0 AND length(trim(idempotency_key)) > 0", name="ck_fundamental_collection_attempts_identity"),
        CheckConstraint("scope_hash ~ '^[0-9a-f]{64}$'", name="ck_fundamental_collection_attempts_scope_hash"),
        UniqueConstraint("provider", "dataset", "idempotency_key", name="uq_fundamental_collection_attempts_idempotency"),
    )


class FundamentalCollectionAttemptEventRecord(Base):
    __tablename__ = "fundamental_collection_attempt_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    attempt_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_collection_attempts.id", ondelete="RESTRICT"), nullable=False)
    event_key: Mapped[str] = mapped_column(String(128), nullable=False)
    event_no: Mapped[int] = mapped_column(BigInteger, nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    fundamental_entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_entities.id", ondelete="RESTRICT"), nullable=True)
    attempt_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    occurred_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    error_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    checkpoint: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    collection_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_collection_runs.id", ondelete="RESTRICT"), nullable=True)
    payload_manifest_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_payload_manifests.id", ondelete="RESTRICT"), nullable=True)
    event_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    __table_args__ = (
        CheckConstraint("event_no > 0", name="ck_fundamental_collection_attempt_events_no"),
        CheckConstraint("attempt_number IS NULL OR attempt_number > 0", name="ck_fundamental_collection_attempt_events_attempt_number"),
        CheckConstraint("event_hash ~ '^[0-9a-f]{64}$'", name="ck_fundamental_collection_attempt_events_hash"),
        CheckConstraint("event_type IN ('STARTED','RESUMED','ENTITY_STARTED','ENTITY_RETRY','ENTITY_SUCCEEDED','ENTITY_FAILED','ENTITY_SKIPPED','INTERRUPTED','COMPLETED','FAILED','CANCELLED')", name="ck_fundamental_collection_attempt_events_type"),
        UniqueConstraint("attempt_id", "event_key", name="uq_fundamental_collection_attempt_event_key"),
        UniqueConstraint("attempt_id", "event_no", name="uq_fundamental_collection_attempt_event_no"),
        Index("ix_fundamental_collection_attempt_event_entity", "fundamental_entity_id", "attempt_id", "event_no"),
    )


class FundamentalCollectionRunPayloadRecord(Base):
    __tablename__ = "fundamental_collection_run_payloads"
    collection_run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_collection_runs.id", ondelete="RESTRICT"), primary_key=True)
    payload_manifest_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_payload_manifests.id", ondelete="RESTRICT"), primary_key=True)
    role: Mapped[str] = mapped_column(String(32), primary_key=True)

    __table_args__ = (CheckConstraint("length(trim(role)) > 0", name="ck_fundamental_collection_run_payload_role"),)


class FundamentalObservationPayloadRecord(Base):
    __tablename__ = "fundamental_observation_payloads"
    observation_id: Mapped[int] = mapped_column(Integer, ForeignKey("fundamental_observations.id", ondelete="RESTRICT"), primary_key=True)
    payload_manifest_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_payload_manifests.id", ondelete="RESTRICT"), primary_key=True)
    role: Mapped[str] = mapped_column(String(32), primary_key=True)

    __table_args__ = (CheckConstraint("length(trim(role)) > 0", name="ck_fundamental_observation_payload_role"),)


class FundamentalCollectionRunObservationRecord(Base):
    __tablename__ = "fundamental_collection_run_observations"
    collection_run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("fundamental_collection_runs.id", ondelete="RESTRICT"), primary_key=True)
    observation_id: Mapped[int] = mapped_column(Integer, ForeignKey("fundamental_observations.id", ondelete="RESTRICT"), primary_key=True)


class FundamentalObservationLineageRecord(Base):
    __tablename__ = "fundamental_observation_lineage"
    observation_id: Mapped[int] = mapped_column(Integer, ForeignKey("fundamental_observations.id", ondelete="RESTRICT"), primary_key=True)
    logical_fact_id: Mapped[str] = mapped_column(String(64), nullable=False)
    logical_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    identity_version: Mapped[str] = mapped_column(String(32), nullable=False)
    identity_payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    supersedes_observation_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("fundamental_observations.id", ondelete="RESTRICT"), nullable=True, unique=True)

    __table_args__ = (
        CheckConstraint("logical_fact_id ~ '^[0-9a-f]{64}$'", name="ck_fundamental_observation_lineage_hash"),
        CheckConstraint("logical_revision IS NULL OR logical_revision > 0", name="ck_fundamental_observation_lineage_revision"),
        CheckConstraint("supersedes_observation_id IS NULL OR supersedes_observation_id <> observation_id", name="ck_fundamental_observation_lineage_not_self"),
        Index("uq_fundamental_observation_lineage_revision", "logical_fact_id", "logical_revision", unique=True, postgresql_where=text("logical_revision IS NOT NULL")),
    )


class MetricRegistryRecord(Base):
    __tablename__ = "metric_registries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    registry_key: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(registry_key)) > 0", name="ck_metric_registries_key_nonempty"),
        CheckConstraint("length(trim(display_name)) > 0", name="ck_metric_registries_name_nonempty"),
        UniqueConstraint("registry_key", name="uq_metric_registries_key"),
        UniqueConstraint("id", "registry_key", name="uq_metric_registries_id_key"),
    )


class RegistryMetricRecord(Base):
    __tablename__ = "registry_metrics"

    registry_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("metric_registries.id", ondelete="RESTRICT"), primary_key=True)
    metric_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(metric_key)) > 0", name="ck_registry_metrics_key_nonempty"),
    )


class MetricDefinitionVersionRecord(Base):
    __tablename__ = "metric_definition_versions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    registry_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    metric_key: Mapped[str] = mapped_column(String(64), nullable=False)
    definition_version: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    accounting_meaning: Mapped[str] = mapped_column(Text, nullable=False)
    value_origin: Mapped[str] = mapped_column(String(16), nullable=False)
    expected_unit_family: Mapped[str] = mapped_column(String(32), nullable=False)
    currency_rule: Mapped[str] = mapped_column(String(32), nullable=False)
    period_type: Mapped[str] = mapped_column(String(16), nullable=False)
    sign_convention: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_scope: Mapped[str] = mapped_column(Text, nullable=False)
    context_dimension_scope: Mapped[str] = mapped_column(Text, nullable=False)
    filing_vintage_policy_requirement: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(definition_version)) > 0 AND length(trim(name)) > 0", name="ck_metric_definition_versions_labels"),
        CheckConstraint("value_origin IN ('REPORTED', 'DERIVED')", name="ck_metric_definition_versions_origin"),
        CheckConstraint("period_type IN ('INSTANT', 'DURATION')", name="ck_metric_definition_versions_period"),
        CheckConstraint("content_hash IS NULL OR content_hash ~ '^[0-9a-f]{64}$'", name="ck_metric_definition_versions_hash"),
        ForeignKeyConstraint(["registry_id", "metric_key"], ["registry_metrics.registry_id", "registry_metrics.metric_key"], name="fk_metric_definition_versions_metric", ondelete="RESTRICT"),
        UniqueConstraint("registry_id", "metric_key", "definition_version", name="uq_metric_definition_versions_label"),
        UniqueConstraint("id", "registry_id", "metric_key", name="uq_metric_definition_versions_identity"),
    )


class TaxonomyMappingVersionRecord(Base):
    __tablename__ = "taxonomy_mapping_versions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    definition_version_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("metric_definition_versions.id", ondelete="RESTRICT"), nullable=False)
    mapping_version: Mapped[str] = mapped_column(String(32), nullable=False)
    mapping_status: Mapped[str] = mapped_column(String(24), nullable=False)
    taxonomy_release_scope: Mapped[str] = mapped_column(Text, nullable=False)
    selection_rule: Mapped[str | None] = mapped_column(Text, nullable=True)
    mapping_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(mapping_version)) > 0 AND length(trim(taxonomy_release_scope)) > 0", name="ck_taxonomy_mapping_versions_labels"),
        CheckConstraint("mapping_status IN ('CANDIDATE', 'REVIEW_REQUIRED', 'CONDITIONAL', 'REJECTED', 'DEPRECATED')", name="ck_taxonomy_mapping_versions_status"),
        CheckConstraint("mapping_hash IS NULL OR mapping_hash ~ '^[0-9a-f]{64}$'", name="ck_taxonomy_mapping_versions_hash"),
        UniqueConstraint("definition_version_id", "mapping_version", name="uq_taxonomy_mapping_versions_label"),
        UniqueConstraint("id", "definition_version_id", name="uq_taxonomy_mapping_versions_identity"),
    )


class TaxonomyMappingConceptRecord(Base):
    __tablename__ = "taxonomy_mapping_concepts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    mapping_version_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("taxonomy_mapping_versions.id", ondelete="RESTRICT"), nullable=False)
    taxonomy_namespace: Mapped[str] = mapped_column(String(128), nullable=False)
    taxonomy_release: Mapped[str] = mapped_column(String(64), nullable=False)
    qname: Mapped[str] = mapped_column(String(256), nullable=False)
    applicability_key: Mapped[str] = mapped_column(String(128), nullable=False)
    disposition: Mapped[str] = mapped_column(String(16), nullable=False)
    applicability_scope: Mapped[str] = mapped_column(Text, nullable=False)
    allowed_unit_constraints: Mapped[str | None] = mapped_column(Text, nullable=True)
    allowed_period_constraints: Mapped[str | None] = mapped_column(Text, nullable=True)
    context_dimension_constraints: Mapped[str | None] = mapped_column(Text, nullable=True)
    explicit_priority: Mapped[int | None] = mapped_column(Integer, nullable=True)
    limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(taxonomy_namespace)) > 0 AND length(trim(taxonomy_release)) > 0 AND length(trim(qname)) > 0 AND length(trim(applicability_key)) > 0", name="ck_taxonomy_mapping_concepts_labels"),
        CheckConstraint("disposition IN ('CANDIDATE', 'APPROVED', 'REJECTED', 'DEPRECATED')", name="ck_taxonomy_mapping_concepts_disposition"),
        CheckConstraint("explicit_priority IS NULL OR explicit_priority > 0", name="ck_taxonomy_mapping_concepts_priority"),
        UniqueConstraint("mapping_version_id", "taxonomy_release", "qname", "applicability_key", name="uq_taxonomy_mapping_concepts_applicability"),
        UniqueConstraint("id", "mapping_version_id", name="uq_taxonomy_mapping_concepts_identity"),
    )


class PolicyVersionRecord(Base):
    __tablename__ = "policy_versions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    policy_id: Mapped[str] = mapped_column(String(8), nullable=False)
    policy_type: Mapped[str] = mapped_column(String(16), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    decision_content: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope: Mapped[str] = mapped_column(Text, nullable=False)
    effective_from: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    effective_until: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reassessment_trigger: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("(policy_type = 'ACCOUNTING' AND policy_id IN ('A01','A02','A03','A04','A05','A06','A07','A08','A09','A10','A11')) OR (policy_type = 'PIT' AND policy_id IN ('P01','P02','P03','P04','P05','P06','P07','P08','P09','P10','P11','P12','P13'))", name="ck_policy_versions_id_type"),
        CheckConstraint("length(trim(policy_version)) > 0 AND length(trim(decision_content)) > 0 AND length(trim(scope)) > 0", name="ck_policy_versions_content"),
        CheckConstraint("effective_until IS NULL OR (effective_from IS NOT NULL AND effective_until > effective_from)", name="ck_policy_versions_effective_range"),
        CheckConstraint("content_hash IS NULL OR content_hash ~ '^[0-9a-f]{64}$'", name="ck_policy_versions_hash"),
        UniqueConstraint("policy_id", "policy_version", name="uq_policy_versions_label"),
        UniqueConstraint("id", "policy_id", name="uq_policy_versions_identity"),
    )


class NormalizationVersionRecord(Base):
    __tablename__ = "normalization_versions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    normalization_version: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    code_artifact_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    configuration_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    supported_scope: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(normalization_version)) > 0 AND length(trim(schema_version)) > 0 AND length(trim(supported_scope)) > 0", name="ck_normalization_versions_labels"),
        CheckConstraint("code_artifact_sha256 IS NULL OR code_artifact_sha256 ~ '^[0-9a-f]{64}$'", name="ck_normalization_versions_code_hash"),
        CheckConstraint("configuration_sha256 IS NULL OR configuration_sha256 ~ '^[0-9a-f]{64}$'", name="ck_normalization_versions_config_hash"),
        UniqueConstraint("normalization_version", name="uq_normalization_versions_label"),
        UniqueConstraint("id", "normalization_version", name="uq_normalization_versions_identity"),
    )


class RegistrySnapshotRecord(Base):
    __tablename__ = "registry_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    registry_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("metric_registries.id", ondelete="RESTRICT"), nullable=False)
    snapshot_version: Mapped[str] = mapped_column(String(32), nullable=False)
    manifest_schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    canonicalization_profile: Mapped[str] = mapped_column(String(64), nullable=False)
    hash_algorithm: Mapped[str] = mapped_column(String(16), nullable=False)
    snapshot_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    release_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(snapshot_version)) > 0 AND length(trim(manifest_schema_version)) > 0", name="ck_registry_snapshots_labels"),
        CheckConstraint("canonicalization_profile = 'sec-fundamental-registry-manifest/v1' AND hash_algorithm = 'SHA-256'", name="ck_registry_snapshots_hash_profile"),
        CheckConstraint("snapshot_hash IS NULL OR snapshot_hash ~ '^[0-9a-f]{64}$'", name="ck_registry_snapshots_hash"),
        UniqueConstraint("registry_id", "snapshot_version", name="uq_registry_snapshots_label"),
        UniqueConstraint("registry_id", "snapshot_hash", name="uq_registry_snapshots_digest"),
        UniqueConstraint("id", "registry_id", name="uq_registry_snapshots_identity"),
    )


class RegistrySnapshotMembershipRecord(Base):
    __tablename__ = "registry_snapshot_memberships"

    snapshot_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    registry_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    metric_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    definition_version_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    mapping_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    normalization_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    review_state: Mapped[str] = mapped_column(String(24), nullable=False)
    effective_from: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    effective_until: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["snapshot_id", "registry_id"], ["registry_snapshots.id", "registry_snapshots.registry_id"], name="fk_registry_snapshot_memberships_snapshot", ondelete="RESTRICT"),
        ForeignKeyConstraint(["registry_id", "metric_key"], ["registry_metrics.registry_id", "registry_metrics.metric_key"], name="fk_registry_snapshot_memberships_metric", ondelete="RESTRICT"),
        ForeignKeyConstraint(["definition_version_id", "registry_id", "metric_key"], ["metric_definition_versions.id", "metric_definition_versions.registry_id", "metric_definition_versions.metric_key"], name="fk_registry_snapshot_memberships_definition", ondelete="RESTRICT"),
        ForeignKeyConstraint(["mapping_version_id", "definition_version_id"], ["taxonomy_mapping_versions.id", "taxonomy_mapping_versions.definition_version_id"], name="fk_registry_snapshot_memberships_mapping", ondelete="RESTRICT"),
        ForeignKeyConstraint(["normalization_version_id"], ["normalization_versions.id"], name="fk_registry_snapshot_memberships_normalization", ondelete="RESTRICT"),
        CheckConstraint("review_state IN ('DRAFT', 'REVIEW_REQUIRED', 'CONDITIONAL', 'APPROVED', 'REJECTED', 'DEPRECATED')", name="ck_registry_snapshot_memberships_review_state"),
        CheckConstraint("effective_until IS NULL OR (effective_from IS NOT NULL AND effective_until > effective_from)", name="ck_registry_snapshot_memberships_effective_range"),
        UniqueConstraint("snapshot_id", "metric_key", "definition_version_id", name="uq_registry_snapshot_memberships_definition"),
        UniqueConstraint("snapshot_id", "metric_key", "definition_version_id", "normalization_version_id", name="uq_registry_snapshot_memberships_run_versions"),
        UniqueConstraint("snapshot_id", "metric_key", "definition_version_id", "mapping_version_id", "normalization_version_id", name="uq_registry_snapshot_memberships_all_versions"),
    )


class RegistrySnapshotPolicyRefRecord(Base):
    __tablename__ = "registry_snapshot_policy_refs"

    snapshot_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    metric_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    policy_id: Mapped[str] = mapped_column(String(8), primary_key=True)
    policy_version_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["snapshot_id", "metric_key"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key"], name="fk_registry_snapshot_policy_refs_membership", ondelete="RESTRICT"),
        ForeignKeyConstraint(["policy_version_id", "policy_id"], ["policy_versions.id", "policy_versions.policy_id"], name="fk_registry_snapshot_policy_refs_policy", ondelete="RESTRICT"),
    )


class RegistrySnapshotDependencyRecord(Base):
    __tablename__ = "registry_snapshot_dependencies"

    snapshot_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    metric_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    dependency_metric_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    input_role: Mapped[str] = mapped_column(String(32), primary_key=True)
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["snapshot_id", "metric_key"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key"], name="fk_registry_snapshot_dependencies_consumer", ondelete="RESTRICT"),
        ForeignKeyConstraint(["snapshot_id", "dependency_metric_key"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key"], name="fk_registry_snapshot_dependencies_input", ondelete="RESTRICT"),
        CheckConstraint("metric_key <> dependency_metric_key", name="ck_registry_snapshot_dependencies_not_self"),
        CheckConstraint("length(trim(input_role)) > 0", name="ck_registry_snapshot_dependencies_role"),
    )


class RegistryApprovalRecord(Base):
    __tablename__ = "registry_approvals"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    target_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    policy_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    mapping_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    snapshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    metric_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    reviewer_issuer: Mapped[str] = mapped_column(String(256), nullable=False)
    reviewer_subject: Mapped[str] = mapped_column(String(256), nullable=False)
    reviewer_role: Mapped[str] = mapped_column(String(128), nullable=False)
    authorization_reference: Mapped[str] = mapped_column(Text, nullable=False)
    decided_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_from: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    effective_until: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retroactive_authorization_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    reassessment_trigger: Mapped[str | None] = mapped_column(Text, nullable=True)
    supersedes_approval_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("registry_approvals.id", name="fk_registry_approvals_supersedes", ondelete="RESTRICT"), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    decision_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(["policy_version_id"], ["policy_versions.id"], name="fk_registry_approvals_policy", ondelete="RESTRICT"),
        ForeignKeyConstraint(["mapping_version_id"], ["taxonomy_mapping_versions.id"], name="fk_registry_approvals_mapping", ondelete="RESTRICT"),
        ForeignKeyConstraint(["snapshot_id", "metric_key"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key"], name="fk_registry_approvals_membership", ondelete="RESTRICT"),
        CheckConstraint("(target_kind = 'POLICY_VERSION' AND policy_version_id IS NOT NULL AND mapping_version_id IS NULL AND snapshot_id IS NULL AND metric_key IS NULL) OR (target_kind = 'MAPPING_VERSION' AND policy_version_id IS NULL AND mapping_version_id IS NOT NULL AND snapshot_id IS NULL AND metric_key IS NULL) OR (target_kind = 'SNAPSHOT_MEMBERSHIP' AND policy_version_id IS NULL AND mapping_version_id IS NULL AND snapshot_id IS NOT NULL AND metric_key IS NOT NULL)", name="ck_registry_approvals_target_shape"),
        CheckConstraint("decision IN ('APPROVE', 'REJECT', 'REQUEST_CHANGES', 'REVOKE_APPROVAL')", name="ck_registry_approvals_decision"),
        CheckConstraint("length(trim(rationale)) > 0 AND length(trim(reviewer_issuer)) > 0 AND length(trim(reviewer_subject)) > 0 AND length(trim(reviewer_role)) > 0 AND length(trim(authorization_reference)) > 0", name="ck_registry_approvals_actor_and_reason"),
        CheckConstraint("decision <> 'APPROVE' OR effective_from IS NOT NULL", name="ck_registry_approvals_approval_requires_effective_from"),
        CheckConstraint("effective_until IS NULL OR (effective_from IS NOT NULL AND effective_until > effective_from)", name="ck_registry_approvals_effective_range"),
        CheckConstraint("effective_from IS NULL OR effective_from >= decided_at OR COALESCE(length(trim(retroactive_authorization_reference)), 0) > 0", name="ck_registry_approvals_retroactive_basis"),
        CheckConstraint("decision_sha256 IS NULL OR decision_sha256 ~ '^[0-9a-f]{64}$'", name="ck_registry_approvals_decision_hash"),
        UniqueConstraint("idempotency_key", name="uq_registry_approvals_idempotency"),
    )


class RegistryEvidenceRecord(Base):
    __tablename__ = "registry_evidence"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    evidence_key: Mapped[str] = mapped_column(String(32), nullable=False)
    artifact_version: Mapped[str] = mapped_column(String(32), nullable=False)
    source_institution: Mapped[str] = mapped_column(String(128), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    source_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    locator: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieved_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False)
    hash_algorithm: Mapped[str | None] = mapped_column(String(16), nullable=True)
    evidence_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    claim_supported: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(evidence_key)) > 0 AND length(trim(artifact_version)) > 0 AND length(trim(source_institution)) > 0 AND length(trim(title)) > 0", name="ck_registry_evidence_labels"),
        CheckConstraint("verification_status IN ('VERIFIED_OFFICIAL', 'VERIFIED_INTERNAL', 'UNVERIFIED', 'ACCESS_BLOCKED', 'PENDING_REVIEW')", name="ck_registry_evidence_status"),
        CheckConstraint("(evidence_hash IS NULL AND hash_algorithm IS NULL) OR (evidence_hash IS NOT NULL AND evidence_hash ~ '^[0-9a-f]{64}$' AND hash_algorithm = 'SHA-256')", name="ck_registry_evidence_hash_pair"),
        CheckConstraint("verification_status <> 'ACCESS_BLOCKED' OR evidence_hash IS NULL", name="ck_registry_evidence_access_blocked_no_hash"),
        UniqueConstraint("evidence_key", "artifact_version", "evidence_hash", name="uq_registry_evidence_artifact_digest"),
    )


class FundamentalObservationPITAssessmentRecord(Base):
    __tablename__ = "fundamental_observation_pit_assessments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    observation_id: Mapped[int] = mapped_column(Integer, nullable=False)
    observation_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    policy_version_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("policy_versions.id", ondelete="RESTRICT"), nullable=False)
    assessment_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    pit_usable_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    timestamp_precision: Mapped[str] = mapped_column(String(16), nullable=False)
    availability_basis: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    assessed_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    content_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(["observation_id", "observation_revision"], ["fundamental_observations.id", "fundamental_observations.revision"], name="fk_fundamental_pit_assessments_observation_revision", ondelete="RESTRICT"),
        CheckConstraint("assessment_revision > 0 AND observation_revision > 0", name="ck_fundamental_pit_assessments_revisions"),
        CheckConstraint("status IN ('ELIGIBLE', 'UNAVAILABLE', 'UNVERIFIED', 'BLOCKED')", name="ck_fundamental_pit_assessments_status"),
        CheckConstraint("timestamp_precision IN ('UNKNOWN', 'DATE', 'SECOND')", name="ck_fundamental_pit_assessments_precision"),
        CheckConstraint("(status = 'ELIGIBLE' AND pit_usable_at IS NOT NULL AND timestamp_precision = 'SECOND' AND availability_basis IS NOT NULL) OR (status <> 'ELIGIBLE' AND pit_usable_at IS NULL)", name="ck_fundamental_pit_assessments_usable_fields"),
        CheckConstraint("content_sha256 IS NULL OR content_sha256 ~ '^[0-9a-f]{64}$'", name="ck_fundamental_pit_assessments_hash"),
        UniqueConstraint("observation_id", "policy_version_id", "assessment_revision", name="uq_fundamental_pit_assessments_revision"),
        UniqueConstraint("id", "observation_id", "observation_revision", name="uq_fundamental_pit_assessments_identity"),
    )


class RegistryEvidenceLinkRecord(Base):
    __tablename__ = "registry_evidence_links"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    evidence_record_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("registry_evidence.id", ondelete="RESTRICT"), nullable=False)
    target_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    definition_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    mapping_concept_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    policy_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    approval_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    snapshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    metric_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pit_assessment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    claim_key: Mapped[str] = mapped_column(String(128), nullable=False)
    locator: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["definition_version_id"], ["metric_definition_versions.id"], name="fk_registry_evidence_links_definition", ondelete="RESTRICT"),
        ForeignKeyConstraint(["mapping_concept_id"], ["taxonomy_mapping_concepts.id"], name="fk_registry_evidence_links_mapping_concept", ondelete="RESTRICT"),
        ForeignKeyConstraint(["policy_version_id"], ["policy_versions.id"], name="fk_registry_evidence_links_policy", ondelete="RESTRICT"),
        ForeignKeyConstraint(["approval_id"], ["registry_approvals.id"], name="fk_registry_evidence_links_approval", ondelete="RESTRICT"),
        ForeignKeyConstraint(["snapshot_id", "metric_key"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key"], name="fk_registry_evidence_links_membership", ondelete="RESTRICT"),
        ForeignKeyConstraint(["pit_assessment_id"], ["fundamental_observation_pit_assessments.id"], name="fk_registry_evidence_links_pit_assessment", ondelete="RESTRICT"),
        CheckConstraint("(target_kind = 'METRIC_DEFINITION_VERSION' AND definition_version_id IS NOT NULL AND mapping_concept_id IS NULL AND policy_version_id IS NULL AND approval_id IS NULL AND snapshot_id IS NULL AND metric_key IS NULL AND pit_assessment_id IS NULL) OR (target_kind = 'MAPPING_CONCEPT' AND definition_version_id IS NULL AND mapping_concept_id IS NOT NULL AND policy_version_id IS NULL AND approval_id IS NULL AND snapshot_id IS NULL AND metric_key IS NULL AND pit_assessment_id IS NULL) OR (target_kind = 'POLICY_VERSION' AND definition_version_id IS NULL AND mapping_concept_id IS NULL AND policy_version_id IS NOT NULL AND approval_id IS NULL AND snapshot_id IS NULL AND metric_key IS NULL AND pit_assessment_id IS NULL) OR (target_kind = 'APPROVAL' AND definition_version_id IS NULL AND mapping_concept_id IS NULL AND policy_version_id IS NULL AND approval_id IS NOT NULL AND snapshot_id IS NULL AND metric_key IS NULL AND pit_assessment_id IS NULL) OR (target_kind = 'SNAPSHOT' AND definition_version_id IS NULL AND mapping_concept_id IS NULL AND policy_version_id IS NULL AND approval_id IS NULL AND snapshot_id IS NOT NULL AND metric_key IS NULL AND pit_assessment_id IS NULL) OR (target_kind = 'SNAPSHOT_MEMBERSHIP' AND definition_version_id IS NULL AND mapping_concept_id IS NULL AND policy_version_id IS NULL AND approval_id IS NULL AND snapshot_id IS NOT NULL AND metric_key IS NOT NULL AND pit_assessment_id IS NULL) OR (target_kind = 'PIT_ASSESSMENT' AND definition_version_id IS NULL AND mapping_concept_id IS NULL AND policy_version_id IS NULL AND approval_id IS NULL AND snapshot_id IS NULL AND metric_key IS NULL AND pit_assessment_id IS NOT NULL)", name="ck_registry_evidence_links_target_shape"),
        CheckConstraint("length(trim(claim_key)) > 0", name="ck_registry_evidence_links_claim"),
        Index("uq_registry_evidence_links_definition", "evidence_record_id", "definition_version_id", "claim_key", unique=True, postgresql_where=text("target_kind = 'METRIC_DEFINITION_VERSION'")),
        Index("uq_registry_evidence_links_mapping", "evidence_record_id", "mapping_concept_id", "claim_key", unique=True, postgresql_where=text("target_kind = 'MAPPING_CONCEPT'")),
        Index("uq_registry_evidence_links_policy", "evidence_record_id", "policy_version_id", "claim_key", unique=True, postgresql_where=text("target_kind = 'POLICY_VERSION'")),
        Index("uq_registry_evidence_links_approval", "evidence_record_id", "approval_id", "claim_key", unique=True, postgresql_where=text("target_kind = 'APPROVAL'")),
        Index("uq_registry_evidence_links_snapshot", "evidence_record_id", "snapshot_id", "claim_key", unique=True, postgresql_where=text("target_kind = 'SNAPSHOT'")),
        Index("uq_registry_evidence_links_membership", "evidence_record_id", "snapshot_id", "metric_key", "claim_key", unique=True, postgresql_where=text("target_kind = 'SNAPSHOT_MEMBERSHIP'")),
        Index("uq_registry_evidence_links_pit_assessment", "evidence_record_id", "pit_assessment_id", "claim_key", unique=True, postgresql_where=text("target_kind = 'PIT_ASSESSMENT'")),
    )


class RegistrySnapshotLifecycleEventRecord(Base):
    __tablename__ = "registry_snapshot_lifecycle_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    snapshot_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("registry_snapshots.id", ondelete="RESTRICT"), nullable=False)
    related_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("registry_snapshots.id", ondelete="RESTRICT"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    actor_issuer: Mapped[str] = mapped_column(String(256), nullable=False)
    actor_subject: Mapped[str] = mapped_column(String(256), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(128), nullable=False)
    authorization_reference: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    evidence_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)

    __table_args__ = (
        CheckConstraint("event_type IN ('ACTIVATE', 'SUPERSEDE', 'REVOKE', 'REACTIVATE')", name="ck_registry_snapshot_lifecycle_event_type"),
        CheckConstraint("snapshot_id IS DISTINCT FROM related_snapshot_id", name="ck_registry_snapshot_lifecycle_not_self"),
        CheckConstraint("length(trim(reason)) > 0 AND length(trim(actor_issuer)) > 0 AND length(trim(actor_subject)) > 0 AND length(trim(actor_role)) > 0 AND length(trim(authorization_reference)) > 0", name="ck_registry_snapshot_lifecycle_actor_reason"),
        CheckConstraint("evidence_digest IS NULL OR evidence_digest ~ '^[0-9a-f]{64}$'", name="ck_registry_snapshot_lifecycle_evidence_hash"),
    )


class FeatureRunRegistryMetricRecord(Base):
    __tablename__ = "feature_run_registry_metrics"

    feature_run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    metric_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    snapshot_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    definition_version_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    mapping_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    normalization_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["feature_run_id", "snapshot_id"], ["feature_runs.id", "feature_runs.registry_snapshot_id"], name="fk_feature_run_registry_metrics_run_snapshot", ondelete="RESTRICT"),
        ForeignKeyConstraint(["snapshot_id", "metric_key", "definition_version_id"], ["registry_snapshot_memberships.snapshot_id", "registry_snapshot_memberships.metric_key", "registry_snapshot_memberships.definition_version_id"], name="fk_feature_run_registry_metrics_membership", ondelete="RESTRICT"),
        ForeignKeyConstraint(["mapping_version_id"], ["taxonomy_mapping_versions.id"], name="fk_feature_run_registry_metrics_mapping", ondelete="RESTRICT"),
    )


class FeatureRunMetricObservationInputRecord(Base):
    __tablename__ = "feature_run_metric_observation_inputs"

    feature_run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    metric_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    observation_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    observation_revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    input_role: Mapped[str] = mapped_column(String(32), primary_key=True)
    pit_assessment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["feature_run_id", "metric_key"], ["feature_run_registry_metrics.feature_run_id", "feature_run_registry_metrics.metric_key"], name="fk_feature_run_metric_observation_inputs_metric", ondelete="RESTRICT"),
        ForeignKeyConstraint(["feature_run_id", "observation_id", "observation_revision"], ["feature_run_fundamental_inputs.feature_run_id", "feature_run_fundamental_inputs.fundamental_observation_id", "feature_run_fundamental_inputs.revision"], name="fk_feature_run_metric_observation_inputs_manifest", ondelete="RESTRICT"),
        ForeignKeyConstraint(["observation_id", "observation_revision"], ["fundamental_observations.id", "fundamental_observations.revision"], name="fk_feature_run_metric_observation_inputs_observation", ondelete="RESTRICT"),
        ForeignKeyConstraint(["pit_assessment_id", "observation_id", "observation_revision"], ["fundamental_observation_pit_assessments.id", "fundamental_observation_pit_assessments.observation_id", "fundamental_observation_pit_assessments.observation_revision"], name="fk_feature_run_metric_observation_inputs_pit", ondelete="RESTRICT"),
        CheckConstraint("length(trim(input_role)) > 0", name="ck_feature_run_metric_observation_inputs_role"),
    )


class FeatureRunDerivedMetricInputRecord(Base):
    __tablename__ = "feature_run_derived_metric_inputs"

    asset_feature_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    feature_run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    metric_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    observation_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    observation_revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    input_role: Mapped[str] = mapped_column(String(32), primary_key=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(["asset_feature_id", "feature_run_id"], ["asset_features.id", "asset_features.feature_run_id"], name="fk_feature_run_derived_metric_inputs_output", ondelete="RESTRICT"),
        ForeignKeyConstraint(["feature_run_id", "metric_key", "observation_id", "observation_revision", "input_role"], ["feature_run_metric_observation_inputs.feature_run_id", "feature_run_metric_observation_inputs.metric_key", "feature_run_metric_observation_inputs.observation_id", "feature_run_metric_observation_inputs.observation_revision", "feature_run_metric_observation_inputs.input_role"], name="fk_feature_run_derived_metric_inputs_input", ondelete="RESTRICT"),
    )

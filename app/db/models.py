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
        Index("ix_feature_runs_asset_cutoff", "asset_id", "data_cutoff_at"),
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

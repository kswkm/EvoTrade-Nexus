import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy import Uuid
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

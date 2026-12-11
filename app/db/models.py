import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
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

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.validators import validate_market_bars
from app.schemas.market import MarketBar
from app.services.alpaca_client import AlpacaClient, AlpacaClientError
from app.services.market_data_service import MarketDataService
from app.services.market_repository import AssetIdentityConflict, MarketDataIntegrityError, register_provider_asset, save_market_bars
from app.services.persistence import PersistenceError
from app.strategies.moving_average import MovingAverageStrategy

router = APIRouter(prefix="/api/v1")


class SignalRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=16)
    close_prices: list[float] = Field(..., min_length=2)


class HistoricalMarketRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=16)
    limit: int = Field(default=30, ge=2, le=1000)
    timeframe: str = Field(default="1Day")


@router.post("/market/signal")
def produce_signal(payload: SignalRequest) -> dict[str, object]:
    strategy = MovingAverageStrategy()
    signal = strategy.generate_signal(payload.close_prices, payload.symbol)
    return {
        "symbol": signal.symbol,
        "direction": signal.direction,
        "confidence": round(signal.confidence, 4),
        "rationale": signal.rationale,
    }


@router.post("/market/historical")
def fetch_historical_market_data(payload: HistoricalMarketRequest) -> dict[str, object]:
    client = AlpacaClient()
    try:
        asset_info = client.get_asset(payload.symbol)
        asset = register_provider_asset(
            provider="alpaca",
            provider_asset_id=str(asset_info["id"]),
            symbol=str(asset_info["symbol"]),
            name=asset_info.get("name"),
            exchange=asset_info.get("exchange"),
            active=str(asset_info.get("status", "")).lower() == "active",
            source="alpaca_paper_asset_catalog",
        )
        raw_bars = client.get_market_data(payload.symbol, limit=payload.limit, timeframe=payload.timeframe)
    except AlpacaClientError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AssetIdentityConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    bars = MarketDataService.normalize_bars(raw_bars)
    valid, reasons = validate_market_bars(bars)
    if not valid:
        return {"symbol": payload.symbol, "valid": False, "reasons": reasons, "bars": []}
    try:
        save_market_bars(
            asset_id=asset.asset_id,
            bars=bars,
            timeframe=payload.timeframe,
            feed="alpaca_default",
            adjustment_type="alpaca_default",
            provider="alpaca",
            source="alpaca_paper",
            collected_at=datetime.now(timezone.utc),
        )
    except PersistenceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except MarketDataIntegrityError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"symbol": payload.symbol, "asset_id": str(asset.asset_id), "valid": True, "count": len(bars), "bars": [bar.model_dump() for bar in bars]}


@router.post("/market/validate")
def validate_market(payload: HistoricalMarketRequest) -> dict[str, object]:
    client = AlpacaClient()
    try:
        raw_bars = client.get_market_data(payload.symbol, limit=payload.limit, timeframe=payload.timeframe)
    except AlpacaClientError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    bars = MarketDataService.normalize_bars(raw_bars)
    valid, reasons = validate_market_bars(bars)
    return {"symbol": payload.symbol, "valid": valid, "reasons": reasons, "count": len(bars)}

from fastapi import APIRouter, Response
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import SessionLocal

router = APIRouter()


@router.get("/health")
def liveness_check() -> dict[str, str]:
    """Confirm the application process can serve requests."""
    return {"status": "alive", "service": "evotrade-ai"}


@router.get("/ready")
def readiness_check(response: Response) -> dict[str, object]:
    """Confirm dependencies required to serve normal requests are available."""
    settings = get_settings()
    try:
        with SessionLocal() as session:
            session.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        db_status = "unavailable"

    if db_status != "ok":
        response.status_code = 503

    return {
        "status": "ready" if db_status == "ok" else "not_ready",
        "service": "evotrade-ai",
        "environment": settings.app_env,
        "database": db_status,
        "alpaca_configured": bool(settings.alpaca_api_key and settings.alpaca_secret_key),
    }

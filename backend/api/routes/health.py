from fastapi import APIRouter

from models.schemas import HealthResponse
from utils.config import get_settings
from vectorstore.qdrant_client import get_vector_store

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    settings = get_settings()
    store = get_vector_store()
    qdrant_ok = store.health_check()

    postgres_status = "unknown"
    try:
        from models.db import get_engine

        engine = get_engine()
        from sqlalchemy import text

        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        postgres_status = "healthy"
    except Exception as e:
        postgres_status = f"unhealthy: {e}"

    return HealthResponse(
        status="healthy" if qdrant_ok else "degraded",
        environment=settings.environment,
        postgres=postgres_status,
        qdrant="healthy" if qdrant_ok else "unhealthy",
        openai_configured=bool(settings.openai_api_key),
    )

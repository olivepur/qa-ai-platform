from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import (
    dashboard,
    generate,
    health,
    ingest,
    rag,
    requirements,
    reuse,
    traceability,
)
from models.db import init_db
from utils.config import get_settings
from utils.logging import setup_logging
from vectorstore.qdrant_client import get_vector_store


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    await init_db()
    get_vector_store().ensure_collections()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="AI Test Automation Intelligence Platform",
        description="RAG-powered test automation intelligence for Gherkin/Cypress",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(ingest.router, prefix="/api/v1")
    app.include_router(rag.router, prefix="/api/v1")
    app.include_router(generate.router, prefix="/api/v1")
    app.include_router(requirements.router, prefix="/api/v1")
    app.include_router(dashboard.router, prefix="/api/v1")
    app.include_router(reuse.router, prefix="/api/v1")
    app.include_router(traceability.router, prefix="/api/v1")

    return app


app = create_app()

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from generation.cypress.generator import CypressGenerator
from generation.gherkin.generator import GherkinGenerator
from models.db import get_db_session
from rag.retriever import RAGRetriever
from rag.reuse_finder import ReuseFinder
from services.traceability_service import TraceabilityService
from services.dashboard_service import DashboardService
from services.ingestion_service import IngestionService
from services.requirements_service import RequirementsService


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async for session in get_db_session():
        yield session


def get_ingestion_service() -> IngestionService:
    return IngestionService()


def get_rag_retriever() -> RAGRetriever:
    return RAGRetriever()


def get_gherkin_generator() -> GherkinGenerator:
    return GherkinGenerator()


def get_cypress_generator() -> CypressGenerator:
    return CypressGenerator()


def get_requirements_service() -> RequirementsService:
    return RequirementsService()


def get_dashboard_service() -> DashboardService:
    return DashboardService()


def get_reuse_finder() -> ReuseFinder:
    return ReuseFinder()


def get_traceability_service() -> TraceabilityService:
    return TraceabilityService()

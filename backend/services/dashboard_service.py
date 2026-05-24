from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db import IngestionLog
from models.schemas import CollectionName, DashboardStats
from vectorstore.qdrant_client import get_vector_store


class DashboardService:
    async def get_stats(self, db: AsyncSession) -> DashboardStats:
        store = get_vector_store()
        req_count = store.count(CollectionName.REQUIREMENTS.value)
        gherkin_count = store.count(CollectionName.GHERKIN_STEPS.value)
        cypress_count = store.count(CollectionName.CYPRESS_IMPLEMENTATIONS.value)
        feature_count = store.count(CollectionName.FEATURE_FILES.value)

        result = await db.execute(
            select(func.max(IngestionLog.created_at))
        )
        last_ingestion = result.scalar()

        return DashboardStats(
            requirements_count=req_count,
            gherkin_steps_count=gherkin_count,
            cypress_implementations_count=cypress_count,
            cypress_steps_count=cypress_count,
            feature_files_count=feature_count,
            total_indexed=req_count + gherkin_count + cypress_count + feature_count,
            last_ingestion=last_ingestion,
        )

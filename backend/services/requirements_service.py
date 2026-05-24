import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db import RequirementRecord
from models.schemas import DocumentSource, GherkinStepItem, RequirementItem
from vectorstore.qdrant_client import get_vector_store

logger = logging.getLogger(__name__)


class RequirementsService:
    async def list_requirements(
        self,
        db: AsyncSession,
        source: DocumentSource | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[RequirementItem]:
        query = select(RequirementRecord).offset(offset).limit(limit)
        if source:
            query = query.where(RequirementRecord.source == source.value)
        query = query.order_by(RequirementRecord.updated_at.desc())

        result = await db.execute(query)
        records = result.scalars().all()

        return [
            RequirementItem(
                id=str(r.id),
                external_id=r.external_id,
                title=r.title,
                description=r.description,
                source=DocumentSource(r.source),
                status=r.status,
                acceptance_criteria=r.acceptance_criteria,
                metadata=r.extra_metadata or {},
                created_at=r.created_at,
            )
            for r in records
        ]

    async def list_gherkin_steps(
        self, limit: int = 100, offset: int = 0
    ) -> list[GherkinStepItem]:
        store = get_vector_store()
        items = store.scroll_all(
            "gherkin_steps", limit=limit, offset=offset
        )
        return [
            GherkinStepItem(
                id=item["id"],
                step_text=item["content"],
                step_type=item["metadata"].get("step_type"),
                file_path=item["metadata"].get("file_path"),
                tags=item["tags"],
                metadata=item["metadata"],
            )
            for item in items
        ]

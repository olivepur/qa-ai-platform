from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_db, get_requirements_service
from models.schemas import DocumentSource, GherkinStepItem, RequirementItem
from services.requirements_service import RequirementsService

router = APIRouter(tags=["Requirements"])


@router.get("/requirements", response_model=list[RequirementItem])
async def list_requirements(
    source: DocumentSource | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    service: RequirementsService = Depends(get_requirements_service),
) -> list[RequirementItem]:
    return await service.list_requirements(db, source, limit, offset)


@router.get("/gherkin-steps", response_model=list[GherkinStepItem])
async def list_gherkin_steps(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    service: RequirementsService = Depends(get_requirements_service),
) -> list[GherkinStepItem]:
    return await service.list_gherkin_steps(limit, offset)

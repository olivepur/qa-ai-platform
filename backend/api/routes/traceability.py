from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_db, get_traceability_service
from models.schemas import TraceabilityGraph
from services.traceability_service import TraceabilityService

router = APIRouter(prefix="/traceability", tags=["Traceability"])


@router.get("/graph", response_model=TraceabilityGraph)
async def get_traceability_graph(
    requirement_id: str | None = Query(None),
    requirement_text: str = Query(""),
    db: AsyncSession = Depends(get_db),
    service: TraceabilityService = Depends(get_traceability_service),
) -> TraceabilityGraph:
    return await service.build_graph_for_requirement(
        db, requirement_text, requirement_id
    )

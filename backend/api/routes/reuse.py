from fastapi import APIRouter, Depends

from api.deps import get_reuse_finder
from models.schemas import ReuseSuggestRequest, ReuseSuggestResponse
from rag.reuse_finder import ReuseFinder

router = APIRouter(prefix="/reuse", tags=["Reuse"])


@router.post("/suggest", response_model=ReuseSuggestResponse)
async def suggest_reusable_steps(
    request: ReuseSuggestRequest,
    finder: ReuseFinder = Depends(get_reuse_finder),
) -> ReuseSuggestResponse:
    """Primary MVP: find existing Gherkin steps before generating new ones."""
    return await finder.suggest(request)

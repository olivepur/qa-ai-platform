from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_cypress_generator, get_db, get_gherkin_generator
from generation.cypress.generator import CypressGenerator
from generation.gherkin.generator import GherkinGenerator
from models.schemas import (
    GenerateCypressRequest,
    GenerateCypressResponse,
    GenerateGherkinRequest,
    GenerateGherkinResponse,
)

router = APIRouter(prefix="/generate", tags=["Generation"])


@router.post("/gherkin", response_model=GenerateGherkinResponse)
async def generate_gherkin(
    request: GenerateGherkinRequest,
    db: AsyncSession = Depends(get_db),
    generator: GherkinGenerator = Depends(get_gherkin_generator),
) -> GenerateGherkinResponse:
    return await generator.generate(request, db=db)


@router.post("/cypress", response_model=GenerateCypressResponse)
async def generate_cypress(
    request: GenerateCypressRequest,
    generator: CypressGenerator = Depends(get_cypress_generator),
) -> GenerateCypressResponse:
    return await generator.generate(request)

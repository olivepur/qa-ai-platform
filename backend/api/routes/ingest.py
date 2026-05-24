from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_db, get_ingestion_service
from models.schemas import (
    CollectionName,
    IngestCodebeamerRequest,
    IngestGitHubRequest,
    IngestJiraRequest,
    IngestResponse,
)
from services.ingestion_service import IngestionService

router = APIRouter(prefix="/ingest", tags=["Ingestion"])


@router.post("/jira", response_model=IngestResponse)
async def ingest_jira(
    request: IngestJiraRequest,
    db: AsyncSession = Depends(get_db),
    service: IngestionService = Depends(get_ingestion_service),
) -> IngestResponse:
    return await service.ingest_jira(request, db)


@router.post("/codebeamer", response_model=IngestResponse)
async def ingest_codebeamer(
    request: IngestCodebeamerRequest,
    db: AsyncSession = Depends(get_db),
    service: IngestionService = Depends(get_ingestion_service),
) -> IngestResponse:
    return await service.ingest_codebeamer(request, db)


@router.post("/github", response_model=IngestResponse)
async def ingest_github(
    request: IngestGitHubRequest,
    db: AsyncSession = Depends(get_db),
    service: IngestionService = Depends(get_ingestion_service),
) -> IngestResponse:
    return await service.ingest_github(request, db)


@router.post("/local", response_model=IngestResponse)
async def ingest_local(
    file: UploadFile = File(...),
    collection: CollectionName = Form(CollectionName.GHERKIN_STEPS),
    tags: str = Form(""),
    db: AsyncSession = Depends(get_db),
    service: IngestionService = Depends(get_ingestion_service),
) -> IngestResponse:
    content = (await file.read()).decode("utf-8", errors="replace")
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    return await service.ingest_local_file(
        file.filename or "upload.txt",
        content,
        collection,
        tag_list,
        db,
    )

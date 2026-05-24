from fastapi import APIRouter, Depends

from api.deps import get_rag_retriever
from models.schemas import RAGQueryRequest, RAGQueryResponse
from rag.retriever import RAGRetriever

router = APIRouter(prefix="/rag", tags=["RAG"])


@router.post("/query", response_model=RAGQueryResponse)
async def query_rag(
    request: RAGQueryRequest,
    retriever: RAGRetriever = Depends(get_rag_retriever),
) -> RAGQueryResponse:
    return await retriever.query(request)

import logging

from embeddings.pipeline import EmbeddingPipeline
from models.schemas import (
    CollectionName,
    RAGQueryRequest,
    RAGQueryResponse,
    RAGQueryResult,
)
from utils.config import get_settings
from vectorstore.qdrant_client import get_vector_store

logger = logging.getLogger(__name__)

COLLECTIONS = [c.value for c in CollectionName]


class RAGRetriever:
    def __init__(self) -> None:
        self._store = get_vector_store()
        self._embeddings = EmbeddingPipeline(self._store)

    async def query(self, request: RAGQueryRequest) -> RAGQueryResponse:
        settings = get_settings()
        top_k = request.top_k or settings.rag_top_k
        query_vector = await self._embeddings.embed_text(request.query)

        collections = (
            [request.collection.value]
            if request.collection
            else COLLECTIONS
        )

        all_results: list[RAGQueryResult] = []
        for collection in collections:
            hits = self._store.search(
                collection=collection,
                query_vector=query_vector,
                top_k=top_k,
                source=request.source.value if request.source else None,
                tags=request.tags or None,
                metadata_filter=request.metadata_filter or None,
            )
            for hit in hits:
                all_results.append(
                    RAGQueryResult(
                        id=hit["id"],
                        source=hit["source"],
                        content=hit["content"],
                        score=hit["score"],
                        metadata=hit["metadata"],
                        tags=hit["tags"],
                    )
                )

        all_results.sort(key=lambda r: r.score, reverse=True)
        all_results = all_results[:top_k]

        return RAGQueryResponse(
            query=request.query,
            results=all_results,
            total=len(all_results),
        )

import hashlib
import logging
import uuid
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels
from qdrant_client.http.exceptions import UnexpectedResponse

from models.schemas import CollectionName
from utils.config import get_settings

logger = logging.getLogger(__name__)

COLLECTION_CONFIG: dict[str, int] = {
    CollectionName.REQUIREMENTS.value: 1536,
    CollectionName.GHERKIN_STEPS.value: 1536,
    CollectionName.CYPRESS_IMPLEMENTATIONS.value: 1536,
    CollectionName.FEATURE_FILES.value: 1536,
}


class QdrantStore:
    def __init__(self) -> None:
        settings = get_settings()
        self._client = QdrantClient(
            host=settings.qdrant_host,
            port=settings.qdrant_port,
            timeout=30,
        )
        self._seen_hashes: dict[str, set[str]] = {}

    def ensure_collections(self) -> None:
        existing = {c.name for c in self._client.get_collections().collections}
        for name, dim in COLLECTION_CONFIG.items():
            if name not in existing:
                logger.info("Creating Qdrant collection: %s", name)
                self._client.create_collection(
                    collection_name=name,
                    vectors_config=qmodels.VectorParams(
                        size=dim, distance=qmodels.Distance.COSINE
                    ),
                )

    def health_check(self) -> bool:
        try:
            self._client.get_collections()
            return True
        except Exception as e:
            logger.warning("Qdrant health check failed: %s", e)
            return False

    @staticmethod
    def content_hash(content: str) -> str:
        return hashlib.sha256(content.strip().encode()).hexdigest()

    @staticmethod
    def to_point_id(doc_id: str) -> str:
        """Qdrant requires UUID or integer IDs."""
        try:
            uuid.UUID(doc_id)
            return doc_id
        except ValueError:
            return str(uuid.uuid5(uuid.NAMESPACE_DNS, doc_id))

    def is_duplicate(self, collection: str, content: str) -> bool:
        """Check dedupe by content hash or dedupe_key payload field."""
        content_hash = self.content_hash(content)
        if collection not in self._seen_hashes:
            self._seen_hashes[collection] = set()
        if content_hash in self._seen_hashes[collection]:
            return True
        results = self._client.scroll(
            collection_name=collection,
            scroll_filter=qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key="dedupe_key",
                        match=qmodels.MatchValue(value=content),
                    )
                ]
            ),
            limit=1,
        )
        if results[0]:
            self._seen_hashes[collection].add(content_hash)
            return True
        results = self._client.scroll(
            collection_name=collection,
            scroll_filter=qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key="content_hash",
                        match=qmodels.MatchValue(value=content_hash),
                    )
                ]
            ),
            limit=1,
        )
        if results[0]:
            self._seen_hashes[collection].add(content_hash)
            return True
        return False

    def upsert(
        self,
        collection: str,
        doc_id: str,
        vector: list[float],
        payload: dict[str, Any],
    ) -> None:
        dedupe = payload.get("dedupe_key") or self.content_hash(
            payload.get("content", "")
        )
        payload["dedupe_key"] = dedupe
        payload["content_hash"] = self.content_hash(dedupe)
        point = qmodels.PointStruct(
            id=self.to_point_id(doc_id),
            vector=vector,
            payload={**payload, "logical_id": doc_id},
        )
        self._client.upsert(collection_name=collection, points=[point])
        if collection not in self._seen_hashes:
            self._seen_hashes[collection] = set()
        self._seen_hashes[collection].add(content_hash)

    def search(
        self,
        collection: str,
        query_vector: list[float],
        top_k: int = 10,
        source: str | None = None,
        tags: list[str] | None = None,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        must_conditions: list[qmodels.FieldCondition] = []
        if source:
            must_conditions.append(
                qmodels.FieldCondition(
                    key="source", match=qmodels.MatchValue(value=source)
                )
            )
        if tags:
            for tag in tags:
                must_conditions.append(
                    qmodels.FieldCondition(
                        key="tags", match=qmodels.MatchAny(any=[tag])
                    )
                )
        if metadata_filter:
            for key, value in metadata_filter.items():
                must_conditions.append(
                    qmodels.FieldCondition(
                        key=f"metadata.{key}",
                        match=qmodels.MatchValue(value=value),
                    )
                )

        query_filter = (
            qmodels.Filter(must=must_conditions) if must_conditions else None
        )

        try:
            results = self._client.search(
                collection_name=collection,
                query_vector=query_vector,
                limit=top_k,
                query_filter=query_filter,
                with_payload=True,
            )
        except UnexpectedResponse:
            logger.warning("Collection %s may not exist yet", collection)
            return []

        return [
            {
                "id": str(hit.id),
                "score": hit.score,
                "source": hit.payload.get("source", ""),
                "content": hit.payload.get("content", ""),
                "metadata": hit.payload.get("metadata", {}),
                "tags": hit.payload.get("tags", []),
            }
            for hit in results
        ]

    def count(self, collection: str) -> int:
        try:
            info = self._client.get_collection(collection)
            return info.points_count or 0
        except Exception:
            return 0

    def scroll_all(
        self, collection: str, limit: int = 100, offset: int = 0
    ) -> list[dict[str, Any]]:
        try:
            results, _ = self._client.scroll(
                collection_name=collection,
                limit=limit,
                offset=offset,
                with_payload=True,
            )
        except Exception:
            return []

        return [
            {
                "id": str(point.id),
                "source": point.payload.get("source", ""),
                "content": point.payload.get("content", ""),
                "metadata": point.payload.get("metadata", {}),
                "tags": point.payload.get("tags", []),
            }
            for point in results
        ]


_store: QdrantStore | None = None


def get_vector_store() -> QdrantStore:
    global _store
    if _store is None:
        _store = QdrantStore()
        _store.ensure_collections()
    return _store

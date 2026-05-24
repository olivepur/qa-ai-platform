import hashlib
import logging
import math
import uuid

from langchain_openai import OpenAIEmbeddings

from models.schemas import CollectionName, DocumentSource, VectorDocument
from utils.config import get_settings
from vectorstore.qdrant_client import QdrantStore

logger = logging.getLogger(__name__)

SEMANTIC_COLLECTIONS = {
    CollectionName.REQUIREMENTS.value,
    CollectionName.GHERKIN_STEPS.value,
    CollectionName.FEATURE_FILES.value,
}


class EmbeddingPipeline:
    def __init__(self, store: QdrantStore | None = None) -> None:
        settings = get_settings()
        self._store = store or QdrantStore()
        self._store.ensure_collections()
        self._embeddings = OpenAIEmbeddings(
            model=settings.openai_embedding_model,
            openai_api_key=settings.openai_api_key or None,
        )

    def _local_embedding(self, text: str, dim: int = 1536) -> list[float]:
        seed = hashlib.sha256(text.encode()).digest()
        vector = [(seed[i % len(seed)] / 255.0) * 2 - 1 for i in range(dim)]
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    async def embed_semantic(self, text: str) -> list[float]:
        """Business / Gherkin semantics."""
        if not get_settings().openai_api_key:
            return self._local_embedding(f"semantic:{text}")
        return await self._embeddings.aembed_query(text)

    async def embed_technical(self, text: str) -> list[float]:
        """Cypress implementation / selectors."""
        if not get_settings().openai_api_key:
            return self._local_embedding(f"technical:{text}")
        return await self._embeddings.aembed_query(text)

    async def embed_for_collection(
        self, collection: CollectionName, text: str, metadata: dict | None = None
    ) -> list[float]:
        kind = (metadata or {}).get("embedding_kind")
        if kind == "technical" or collection == CollectionName.CYPRESS_IMPLEMENTATIONS:
            return await self.embed_technical(text)
        if collection.value in SEMANTIC_COLLECTIONS or kind == "semantic":
            return await self.embed_semantic(text)
        return await self.embed_semantic(text)

    def _duplicate_key(self, collection: CollectionName, doc: VectorDocument) -> str:
        """Collection-specific deduplication keys."""
        if collection == CollectionName.GHERKIN_STEPS:
            norm = doc.metadata.get("step_normalized")
            if norm:
                return f"gherkin:{norm}"
        if collection == CollectionName.CYPRESS_IMPLEMENTATIONS:
            pat = doc.metadata.get("step") or doc.metadata.get("step_pattern", "")
            src = doc.metadata.get("source", "")
            return f"cypress:{pat}:{src}"
        return doc.content.strip()

    async def index_automation_document(
        self,
        collection: CollectionName,
        doc: VectorDocument,
    ) -> bool:
        """
        Index without naive character chunking — one vector per logical asset.
        """
        dedupe_content = self._duplicate_key(collection, doc)
        if self._store.is_duplicate(collection.value, dedupe_content):
            logger.debug("Skipping duplicate %s: %s", collection.value, doc.id)
            return False

        vector = await self.embed_for_collection(collection, doc.content, doc.metadata)
        payload = {
            "id": doc.id,
            "source": doc.source.value,
            "content": doc.content,
            "metadata": doc.metadata,
            "tags": doc.tags,
            "dedupe_key": dedupe_content,
        }
        self._store.upsert(collection.value, doc.id, vector, payload)
        return True

    async def index_document(
        self,
        collection: CollectionName,
        doc: VectorDocument,
    ) -> bool:
        if collection in (
            CollectionName.GHERKIN_STEPS,
            CollectionName.CYPRESS_IMPLEMENTATIONS,
            CollectionName.FEATURE_FILES,
        ):
            return await self.index_automation_document(collection, doc)

        if self._store.is_duplicate(collection.value, doc.content):
            return False
        vector = await self.embed_semantic(doc.content)
        payload = {
            "id": doc.id,
            "source": doc.source.value,
            "content": doc.content,
            "metadata": doc.metadata,
            "tags": doc.tags,
        }
        self._store.upsert(collection.value, doc.id, vector, payload)
        return True

    async def index_batch(
        self,
        collection: CollectionName,
        documents: list[VectorDocument],
    ) -> tuple[int, int]:
        indexed = skipped = 0
        for doc in documents:
            if await self.index_document(collection, doc):
                indexed += 1
            else:
                skipped += 1
        return indexed, skipped

    @staticmethod
    def make_document(
        content: str,
        source: DocumentSource,
        doc_id: str | None = None,
        metadata: dict | None = None,
        tags: list[str] | None = None,
    ) -> VectorDocument:
        return VectorDocument(
            id=doc_id or str(uuid.uuid4()),
            source=source,
            content=content,
            metadata=metadata or {},
            tags=tags or [],
        )

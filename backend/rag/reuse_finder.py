"""
Primary MVP capability: find and rank reusable Gherkin steps before generating new ones.
"""

import logging
import re

from embeddings.pipeline import EmbeddingPipeline
from models.schemas import (
    CollectionName,
    ReusableStep,
    ReuseSuggestRequest,
    ReuseSuggestResponse,
)
from vectorstore.qdrant_client import get_vector_store

logger = logging.getLogger(__name__)


def _normalize_step_text(text: str) -> str:
    return re.sub(
        r"^(given|when|then|and|but)\s+",
        "",
        text.strip(),
        flags=re.IGNORECASE,
    ).lower()


class ReuseFinder:
    def __init__(self) -> None:
        self._store = get_vector_store()
        self._embeddings = EmbeddingPipeline(self._store)

    async def suggest(self, request: ReuseSuggestRequest) -> ReuseSuggestResponse:
        query = request.requirement
        semantic_vector = await self._embeddings.embed_semantic(query)

        gherkin_hits = self._store.search(
            collection=CollectionName.GHERKIN_STEPS.value,
            query_vector=semantic_vector,
            top_k=request.top_k,
        )

        reusable: list[ReusableStep] = []
        seen: set[str] = set()

        for hit in gherkin_hits:
            if hit["score"] < request.min_score:
                continue
            meta = hit.get("metadata", {})
            step_text = meta.get("step") or hit["content"]
            norm = meta.get("step_normalized") or _normalize_step_text(step_text)
            if norm in seen:
                continue
            seen.add(norm)

            cypress_impl, cypress_src = await self._find_cypress_for_step(
                step_text, norm
            )

            reusable.append(
                ReusableStep(
                    step_text=step_text,
                    score=hit["score"],
                    source=hit.get("source", "github"),
                    feature=meta.get("feature"),
                    scenario=meta.get("scenario"),
                    file_path=meta.get("source") or meta.get("file_path"),
                    tags=hit.get("tags", meta.get("tags", [])),
                    cypress_implementation=cypress_impl,
                    cypress_source=cypress_src,
                    metadata=meta,
                )
            )

        reuse_ratio = min(1.0, len(reusable) / max(request.top_k, 1))

        return ReuseSuggestResponse(
            requirement=query,
            reusable_steps=reusable,
            total_candidates=len(gherkin_hits),
            reuse_ratio=reuse_ratio,
        )

    async def _find_cypress_for_step(
        self, step_text: str, normalized: str
    ) -> tuple[str | None, str | None]:
        """Match Gherkin step to Cypress implementation via technical embedding."""
        pattern = _normalize_step_text(step_text)
        technical_vector = await self._embeddings.embed_technical(
            f"Step pattern: {pattern}\nGherkin: {step_text}"
        )
        hits = self._store.search(
            collection=CollectionName.CYPRESS_IMPLEMENTATIONS.value,
            query_vector=technical_vector,
            top_k=3,
        )
        for hit in hits:
            meta = hit.get("metadata", {})
            impl_pat = meta.get("step") or meta.get("step_pattern", "")
            if impl_pat and (
                pattern in _normalize_step_text(impl_pat)
                or _normalize_step_text(impl_pat) in pattern
            ):
                return meta.get("implementation"), meta.get("source")
        if hits:
            meta = hits[0].get("metadata", {})
            return meta.get("implementation"), meta.get("source")
        return None, None

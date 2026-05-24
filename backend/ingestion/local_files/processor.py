import logging
from pathlib import Path

from ingestion.github.parsers import CypressStepParser, FeatureFileParser
from models.schemas import CollectionName, DocumentSource, VectorDocument

logger = logging.getLogger(__name__)


class LocalFileProcessor:
    def __init__(self) -> None:
        self._feature_parser = FeatureFileParser()
        self._cypress_parser = CypressStepParser()

    async def process_upload(
        self,
        filename: str,
        content: str,
        collection: CollectionName,
        tags: list[str] | None = None,
    ) -> list[VectorDocument]:
        tags = tags or []
        path = filename.replace("\\", "/")
        if not path.startswith(("features/", "step-definitions/", "support/")):
            if filename.endswith(".feature"):
                path = f"features/{filename}"
            elif filename.endswith((".js", ".ts")):
                path = f"step-definitions/{filename}"

        if filename.endswith(".feature"):
            return self._process_feature_file(path, content, tags)
        if filename.endswith((".js", ".ts")):
            return self._process_cypress_file(path, content, tags)
        return [
            VectorDocument(
                id=f"local_{filename}_{hash(content) & 0xFFFFFFFF:08x}",
                source=DocumentSource.LOCAL,
                content=content,
                metadata={"filename": filename, "embedding_kind": "semantic"},
                tags=tags + ["local"],
            )
        ]

    def _process_feature_file(
        self, path: str, content: str, tags: list[str]
    ) -> list[VectorDocument]:
        docs: list[VectorDocument] = []
        chunks, steps = self._feature_parser.parse(content, path)

        for chunk in chunks:
            docs.append(
                VectorDocument(
                    id=f"local_ff_{Path(path).stem}_{hash(chunk.scenario) & 0xFFFF:04x}",
                    source=DocumentSource.LOCAL,
                    content=chunk.content,
                    metadata={
                        "type": "feature_scenario",
                        "feature": chunk.feature,
                        "scenario": chunk.scenario,
                        "file_path": path,
                        "embedding_kind": "semantic",
                    },
                    tags=tags + ["feature", "local"],
                )
            )

        seen: set[str] = set()
        for step in steps:
            norm = step.normalized_step()
            if norm in seen:
                continue
            seen.add(norm)
            meta = step.to_dict()
            meta["embedding_kind"] = "semantic"
            docs.append(
                VectorDocument(
                    id=f"local_gs_{hash(norm) & 0xFFFFFFFF:08x}",
                    source=DocumentSource.LOCAL,
                    content=step.step,
                    metadata=meta,
                    tags=tags + ["gherkin", step.keyword.lower(), "local"],
                )
            )
        return docs

    def _process_cypress_file(
        self, path: str, content: str, tags: list[str]
    ) -> list[VectorDocument]:
        impls = self._cypress_parser.parse_file(content, path)
        docs = []
        for impl in impls:
            meta = impl.to_dict()
            meta["embedding_kind"] = "technical"
            docs.append(
                VectorDocument(
                    id=f"local_cy_{hash(impl.step_pattern + path) & 0xFFFFFFFF:08x}",
                    source=DocumentSource.LOCAL,
                    content=f"Step: {impl.step_pattern}\n{impl.implementation}",
                    metadata=meta,
                    tags=tags + ["cypress", "local"],
                )
            )
        return docs

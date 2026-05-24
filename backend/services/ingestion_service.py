import logging

from sqlalchemy.ext.asyncio import AsyncSession

from embeddings.pipeline import EmbeddingPipeline
from ingestion.codebeamer.client import CodebeamerClient
from ingestion.github.client import GitHubClient
from ingestion.github.parsers import ParsedGherkinStep
from ingestion.jira.client import JiraClient
from ingestion.local_files.processor import LocalFileProcessor
from models.db import IngestionLog, RequirementRecord
from models.schemas import (
    CollectionName,
    IngestCodebeamerRequest,
    IngestGitHubRequest,
    IngestJiraRequest,
    IngestResponse,
)
from services.traceability_service import TraceabilityService
from sqlalchemy import select

logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(self) -> None:
        self._pipeline = EmbeddingPipeline()
        self._jira = JiraClient()
        self._codebeamer = CodebeamerClient()
        self._github = GitHubClient()
        self._local = LocalFileProcessor()
        self._traceability = TraceabilityService()

    async def ingest_jira(
        self, request: IngestJiraRequest, db: AsyncSession
    ) -> IngestResponse:
        issues = await self._jira.fetch_issues(
            project_key=request.project_key,
            issue_types=request.issue_types,
            max_results=request.max_results,
        )
        documents = self._jira.to_vector_documents(issues)
        indexed, skipped = await self._pipeline.index_batch(
            CollectionName.REQUIREMENTS, documents
        )

        for issue in issues:
            await self._upsert_requirement(db, issue, "jira")

        await self._log_ingestion(db, "jira", indexed, skipped, {"issues": len(issues)})

        return IngestResponse(
            success=True,
            documents_indexed=indexed,
            duplicates_skipped=skipped,
            message=f"Indexed {indexed} Jira documents ({skipped} duplicates skipped)",
            details={"source": "jira", "issues_fetched": len(issues)},
        )

    async def ingest_codebeamer(
        self, request: IngestCodebeamerRequest, db: AsyncSession
    ) -> IngestResponse:
        items = await self._codebeamer.fetch_items(
            project_id=request.project_id,
            item_types=request.item_types,
            max_results=request.max_results,
        )
        documents = self._codebeamer.to_vector_documents(items)
        indexed, skipped = await self._pipeline.index_batch(
            CollectionName.REQUIREMENTS, documents
        )

        for item in items:
            await self._upsert_requirement(
                db,
                {
                    "id": item["id"],
                    "title": item["title"],
                    "description": item.get("description", ""),
                    "status": item.get("status", ""),
                    "acceptance_criteria": "",
                },
                "codebeamer",
            )

        await self._log_ingestion(
            db, "codebeamer", indexed, skipped, {"items": len(items)}
        )

        return IngestResponse(
            success=True,
            documents_indexed=indexed,
            duplicates_skipped=skipped,
            message=f"Indexed {indexed} Codebeamer documents",
            details={"source": "codebeamer", "items_fetched": len(items)},
        )

    async def ingest_github(
        self, request: IngestGitHubRequest, db: AsyncSession
    ) -> IngestResponse:
        repo = request.repo or self._github.repo
        assets = await self._github.fetch_automation_assets(
            owner=request.owner,
            repo=repo,
            branch=request.branch,
            changed_paths=request.changed_paths,
        )
        doc_map = self._github.to_vector_documents(assets, repo=repo)

        total_indexed = 0
        total_skipped = 0
        for collection, docs in doc_map.items():
            indexed, skipped = await self._pipeline.index_batch(collection, docs)
            total_indexed += indexed
            total_skipped += skipped

        gherkin_dicts = [
            s.to_dict()
            for s in assets.get("gherkin_steps", [])
            if isinstance(s, ParsedGherkinStep)
        ]
        cypress_dicts = [
            i.to_dict()
            for i in assets.get("cypress_implementations", [])
            + assets.get("support_utils", [])
        ]
        trace_count = await self._traceability.persist_links_from_ingestion(
            db, gherkin_dicts, cypress_dicts, repo or ""
        )

        mode = "incremental" if request.changed_paths else "selective_full"
        await self._log_ingestion(
            db,
            "github",
            total_indexed,
            total_skipped,
            {
                "mode": mode,
                "feature_chunks": len(assets.get("feature_chunks", [])),
                "gherkin_steps": len(assets.get("gherkin_steps", [])),
                "cypress_implementations": len(
                    assets.get("cypress_implementations", [])
                ),
                "support_utils": len(assets.get("support_utils", [])),
                "traceability_links": trace_count,
                "repo": repo,
            },
        )

        return IngestResponse(
            success=True,
            documents_indexed=total_indexed,
            duplicates_skipped=total_skipped,
            message=(
                f"Indexed {total_indexed} automation assets from {repo} "
                f"({mode}, {total_skipped} duplicates skipped)"
            ),
            details={
                "source": "github",
                "repo": repo,
                "mode": mode,
                "paths_indexed": request.changed_paths,
                "feature_chunks": len(assets.get("feature_chunks", [])),
                "gherkin_steps": len(assets.get("gherkin_steps", [])),
                "cypress_implementations": len(
                    assets.get("cypress_implementations", [])
                ),
                "traceability_links": trace_count,
            },
        )

    async def ingest_local_file(
        self,
        filename: str,
        content: str,
        collection: CollectionName,
        tags: list[str],
        db: AsyncSession,
    ) -> IngestResponse:
        documents = await self._local.process_upload(
            filename, content, collection, tags
        )

        if filename.endswith(".feature"):
            ff_docs = [d for d in documents if "feature" in d.tags]
            gs_docs = [
                d for d in documents if "gherkin" in d.tags and "feature" not in d.tags
            ]
            idx1, skip1 = await self._pipeline.index_batch(
                CollectionName.FEATURE_FILES, ff_docs
            )
            idx2, skip2 = await self._pipeline.index_batch(
                CollectionName.GHERKIN_STEPS, gs_docs
            )
            indexed, skipped = idx1 + idx2, skip1 + skip2
        else:
            indexed, skipped = await self._pipeline.index_batch(collection, documents)

        await self._log_ingestion(
            db, "local", indexed, skipped, {"filename": filename}
        )

        return IngestResponse(
            success=True,
            documents_indexed=indexed,
            duplicates_skipped=skipped,
            message=f"Indexed {indexed} documents from {filename}",
            details={"filename": filename, "collection": collection.value},
        )

    async def _upsert_requirement(
        self, db: AsyncSession, issue: dict, source: str
    ) -> None:
        external_id = f"{source}_{issue['id']}"
        result = await db.execute(
            select(RequirementRecord).where(
                RequirementRecord.external_id == external_id
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            existing.title = issue["title"]
            existing.description = issue.get("description", "")
            existing.status = issue.get("status", "")
            existing.acceptance_criteria = issue.get("acceptance_criteria", "")
        else:
            db.add(
                RequirementRecord(
                    external_id=external_id,
                    title=issue["title"],
                    description=issue.get("description", ""),
                    source=source,
                    status=issue.get("status", ""),
                    acceptance_criteria=issue.get("acceptance_criteria", ""),
                    extra_metadata={"type": issue.get("type", "")},
                )
            )

    async def _log_ingestion(
        self,
        db: AsyncSession,
        source: str,
        indexed: int,
        skipped: int,
        details: dict,
    ) -> None:
        db.add(
            IngestionLog(
                source=source,
                documents_indexed=indexed,
                duplicates_skipped=skipped,
                status="success",
                details=details,
            )
        )

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db import RequirementRecord, TraceabilityLink
from models.schemas import (
    TraceabilityEdge,
    TraceabilityGraph,
    TraceabilityNode,
)

logger = logging.getLogger(__name__)


class TraceabilityService:
    async def build_graph_for_requirement(
        self,
        db: AsyncSession,
        requirement_text: str,
        requirement_id: str | None = None,
        reusable_steps: list | None = None,
    ) -> TraceabilityGraph:
        nodes: list[TraceabilityNode] = []
        edges: list[TraceabilityEdge] = []

        req_node_id = requirement_id or "req_analyzed"
        nodes.append(
            TraceabilityNode(
                id=req_node_id,
                label=requirement_text[:120],
                type="requirement",
                metadata={"full_text": requirement_text},
            )
        )

        if requirement_id:
            result = await db.execute(
                select(RequirementRecord).where(
                    RequirementRecord.external_id == requirement_id
                )
            )
            rec = result.scalar_one_or_none()
            if rec:
                nodes[0].label = rec.title
                nodes[0].metadata["source"] = rec.source

        if requirement_id:
            links_q = await db.execute(
                select(TraceabilityLink).where(
                    TraceabilityLink.requirement_external_id == requirement_id
                )
            )
            db_links = links_q.scalars().all()
        else:
            db_links = []

        feature_paths: set[str] = set()
        for link in db_links:
            if link.feature_file_path:
                feature_paths.add(link.feature_file_path)

        for step in reusable_steps or []:
            meta = getattr(step, "metadata", {}) or {}
            fp = getattr(step, "file_path", None) or meta.get("source")
            if fp:
                feature_paths.add(fp)

        for fp in feature_paths:
            fid = f"feature_{hash(fp) & 0xFFFFFFFF:08x}"
            nodes.append(
                TraceabilityNode(id=fid, label=fp, type="feature_file", metadata={"path": fp})
            )
            edges.append(
                TraceabilityEdge(source=req_node_id, target=fid, relation="covered_by")
            )

        for i, step in enumerate(reusable_steps or []):
            sid = f"gherkin_{i}"
            step_text = getattr(step, "step_text", str(step))
            meta = getattr(step, "metadata", {}) or {}
            nodes.append(
                TraceabilityNode(
                    id=sid,
                    label=step_text,
                    type="gherkin_step",
                    metadata={
                        "feature": getattr(step, "feature", None) or meta.get("feature"),
                        "scenario": getattr(step, "scenario", None) or meta.get("scenario"),
                        "score": getattr(step, "score", None),
                    },
                )
            )
            fp = getattr(step, "file_path", None) or meta.get("source")
            if fp:
                fid = f"feature_{hash(fp) & 0xFFFFFFFF:08x}"
                edges.append(TraceabilityEdge(source=fid, target=sid, relation="contains"))
            else:
                edges.append(
                    TraceabilityEdge(source=req_node_id, target=sid, relation="satisfied_by")
                )

            cy_src = getattr(step, "cypress_source", None)
            cy_impl = getattr(step, "cypress_implementation", None)
            if cy_impl or cy_src:
                cid = f"cypress_{i}"
                nodes.append(
                    TraceabilityNode(
                        id=cid,
                        label=cy_src or "Cypress implementation",
                        type="cypress_implementation",
                        metadata={"implementation_preview": (cy_impl or "")[:300]},
                    )
                )
                edges.append(
                    TraceabilityEdge(source=sid, target=cid, relation="implemented_by")
                )

        return TraceabilityGraph(
            requirement_id=requirement_id,
            nodes=nodes,
            edges=edges,
        )

    async def persist_links_from_ingestion(
        self,
        db: AsyncSession,
        gherkin_steps: list[dict],
        cypress_impls: list[dict],
        repo: str,
    ) -> int:
        """Build traceability links from parsed GitHub assets."""
        count = 0
        cypress_by_pattern = {
            (i.get("step") or i.get("step_pattern", "")).lower(): i
            for i in cypress_impls
        }

        for step in gherkin_steps:
            norm = step.get("step_normalized", "")
            pattern_key = norm
            cy = cypress_by_pattern.get(pattern_key, {})
            for pat, impl in cypress_by_pattern.items():
                if pat and (pat in norm or norm in pat):
                    cy = impl
                    break

            jira_ids = step.get("jira_ids") or []
            req_id = jira_ids[0] if jira_ids else None

            db.add(
                TraceabilityLink(
                    requirement_external_id=f"jira_{req_id}" if req_id else None,
                    feature_file_path=step.get("source"),
                    gherkin_step_normalized=norm,
                    gherkin_step_text=step.get("step"),
                    cypress_source_path=cy.get("source"),
                    cypress_step_pattern=cy.get("step") or cy.get("step_pattern"),
                    jira_ids=jira_ids,
                    codebeamer_ids=step.get("codebeamer_ids"),
                    repo=repo,
                )
            )
            count += 1
        return count

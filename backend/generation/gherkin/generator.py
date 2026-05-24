import json
import logging
from pathlib import Path

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from models.schemas import (
    GenerateGherkinRequest,
    GenerateGherkinResponse,
    ReuseSuggestRequest,
)
from rag.reuse_finder import ReuseFinder
from services.traceability_service import TraceabilityService
from utils.config import get_settings

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parent.parent.parent / "prompts" / "gherkin_generator.txt"


class GherkinGenerator:
    def __init__(self) -> None:
        settings = get_settings()
        self._reuse_finder = ReuseFinder()
        self._traceability = TraceabilityService()
        self._llm = ChatOpenAI(
            model=settings.openai_chat_model,
            openai_api_key=settings.openai_api_key or None,
            temperature=0.2,
        )
        self._system_prompt = PROMPT_PATH.read_text(encoding="utf-8")

    async def generate(
        self, request: GenerateGherkinRequest, db=None
    ) -> GenerateGherkinResponse:
        # Step 1–3: Reuse-first — search existing steps before any generation
        reuse_response = await self._reuse_finder.suggest(
            ReuseSuggestRequest(
                requirement=request.requirement,
                top_k=request.top_k_steps,
                min_score=0.45,
            )
        )
        reusable = reuse_response.reusable_steps

        reusable_lines = "\n".join(
            f"- [{s.score:.0%}] {s.step_text} (from {s.file_path or 'kb'})"
            for s in reusable
        )

        user_message = f"""Requirement:
{request.requirement}

MANDATORY: Reuse these existing steps from the knowledge base (do NOT recreate them):
{reusable_lines or "None found — generate all steps as missing."}

Identify ONLY steps that are NOT covered by the reusable list above.
Generate a feature file that uses reusable steps verbatim where applicable."""

        if not get_settings().openai_api_key:
            return await self._fallback_generate(request, reusable, db)

        response = await self._llm.ainvoke(
            [
                SystemMessage(content=self._system_prompt),
                HumanMessage(content=user_message),
            ]
        )

        try:
            content = response.content
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            parsed = json.loads(content.strip())
        except (json.JSONDecodeError, IndexError):
            logger.warning("Failed to parse LLM response, using fallback")
            return await self._fallback_generate(request, reusable, db)

        llm_reusable = parsed.get("reusable_steps", [])
        merged_reusable = reusable
        if llm_reusable:
            existing_texts = {s.step_text.lower() for s in reusable}
            for s in llm_reusable:
                if s.lower() not in existing_texts:
                    from models.schemas import ReusableStep

                    merged_reusable.append(
                        ReusableStep(step_text=s, score=0.0, source="llm_suggested")
                    )

        trace_graph = None
        if db:
            trace_graph = await self._traceability.build_graph_for_requirement(
                db,
                request.requirement,
                request.requirement_id,
                merged_reusable,
            )

        return GenerateGherkinResponse(
            requirement=request.requirement,
            reusable_steps=merged_reusable,
            missing_steps=parsed.get("missing_steps", []),
            generated_feature=parsed.get("generated_feature", ""),
            context_used=len(reusable),
            traceability=trace_graph,
        )

    async def _fallback_generate(
        self, request: GenerateGherkinRequest, reusable: list, db=None
    ) -> GenerateGherkinResponse:
        missing = [
            "Given the requirement context is set up",
            "When the user performs the required action",
            "Then the expected outcome is verified",
        ]
        feature = f"Feature: Generated from requirement\n  {request.requirement[:80]}\n\n  Scenario: Verify requirement\n"
        for step in reusable[:5]:
            feature += f"    {step.step_text}\n"
        for step in missing:
            if not any(step.lower() in r.step_text.lower() for r in reusable):
                feature += f"    {step}\n"

        trace_graph = None
        if db:
            trace_graph = await self._traceability.build_graph_for_requirement(
                db, request.requirement, request.requirement_id, reusable
            )

        return GenerateGherkinResponse(
            requirement=request.requirement,
            reusable_steps=reusable,
            missing_steps=[s for s in missing if s not in [r.step_text for r in reusable]],
            generated_feature=feature,
            context_used=len(reusable),
            traceability=trace_graph,
        )

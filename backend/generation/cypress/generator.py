import json
import logging
from pathlib import Path

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from models.schemas import (
    CollectionName,
    CypressSnippet,
    GenerateCypressRequest,
    GenerateCypressResponse,
    RAGQueryRequest,
)
from rag.retriever import RAGRetriever
from utils.config import get_settings

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).parent.parent.parent / "prompts" / "cypress_generator.txt"


class CypressGenerator:
    def __init__(self) -> None:
        settings = get_settings()
        self._retriever = RAGRetriever()
        self._llm = ChatOpenAI(
            model=settings.openai_chat_model,
            openai_api_key=settings.openai_api_key or None,
            temperature=0.2,
        )
        self._system_prompt = PROMPT_PATH.read_text(encoding="utf-8")

    async def generate(
        self, request: GenerateCypressRequest
    ) -> GenerateCypressResponse:
        context_text = ""
        if request.existing_patterns:
            for step in request.gherkin_steps[:5]:
                rag_response = await self._retriever.query(
                    RAGQueryRequest(
                        query=step,
                        collection=CollectionName.CYPRESS_IMPLEMENTATIONS,
                        top_k=3,
                    )
                )
                for r in rag_response.results:
                    context_text += f"\nPattern match [{r.score:.2f}]:\n{r.content}\n"

        steps_text = "\n".join(f"- {s}" for s in request.gherkin_steps)
        user_message = f"""Gherkin steps to implement:
{steps_text}

Requirement context:
{request.requirement or "N/A"}

Existing Cypress implementations:
{context_text or "No existing patterns found."}
"""

        if not get_settings().openai_api_key:
            return self._fallback_generate(request)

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
            return self._fallback_generate(request)

        implementations = [
            CypressSnippet(
                step_pattern=impl.get("step_pattern", ""),
                implementation=impl.get("implementation", ""),
                reusable=impl.get("reusable", True),
            )
            for impl in parsed.get("implementations", [])
        ]

        return GenerateCypressResponse(
            implementations=implementations,
            full_code=parsed.get("full_code", ""),
            reusable_snippets=parsed.get("reusable_snippets", []),
        )

    def _fallback_generate(
        self, request: GenerateCypressRequest
    ) -> GenerateCypressResponse:
        implementations = []
        lines = ["import { Given, When, Then } from '@badeball/cypress-cucumber-preprocessor';", ""]

        for step in request.gherkin_steps:
            keyword = step.split()[0] if step else "Given"
            pattern = step[len(keyword):].strip() if len(step.split()) > 1 else step
            impl = f"""{keyword}('{pattern}', () => {{
  // TODO: Implement step - {step}
  cy.log('{step}');
}});"""
            implementations.append(
                CypressSnippet(
                    step_pattern=pattern,
                    implementation=impl,
                    reusable=False,
                )
            )
            lines.append(impl)
            lines.append("")

        return GenerateCypressResponse(
            implementations=implementations,
            full_code="\n".join(lines),
            reusable_snippets=[],
        )

import base64
import logging
from typing import Any

import httpx

from ingestion.github.parsers import (
    CypressStepParser,
    FeatureFileParser,
    ParsedCypressImplementation,
    ParsedGherkinStep,
    ParsedScenarioChunk,
)
from ingestion.github.paths import classify_automation_path, is_allowed_automation_path
from models.schemas import CollectionName, DocumentSource, VectorDocument
from utils.config import get_settings

logger = logging.getLogger(__name__)

DEFAULT_INGEST_ROOTS = ("features", "step-definitions", "support")


class GitHubClient:
    """Selective indexer for external Cypress + Cucumber automation repositories."""

    def __init__(self) -> None:
        settings = get_settings()
        self.token = settings.github_token
        self.owner = settings.github_owner
        self.repo = settings.github_repo
        self.branch = settings.github_branch
        self._feature_parser = FeatureFileParser()
        self._cypress_parser = CypressStepParser()

    @property
    def is_configured(self) -> bool:
        return bool(self.token and self.owner and self.repo)

    async def fetch_automation_assets(
        self,
        owner: str | None = None,
        repo: str | None = None,
        branch: str | None = None,
        changed_paths: list[str] | None = None,
    ) -> dict[str, list[Any]]:
        """
        Fetch only allowed automation paths.
        If changed_paths is set, index only those files (incremental mode).
        """
        if not self.is_configured:
            logger.warning("GitHub not configured, returning sample automation assets")
            return self._sample_assets()

        owner = owner or self.owner
        repo = repo or self.repo
        branch = branch or self.branch

        if changed_paths:
            return await self._fetch_paths_incremental(
                owner, repo, branch, changed_paths
            )

        tree_paths = await self._list_repo_tree(owner, repo, branch)
        allowed = [p for p in tree_paths if is_allowed_automation_path(p)]
        logger.info(
            "Selective GitHub scan %s/%s: %d allowed paths (of %d total files)",
            owner,
            repo,
            len(allowed),
            len(tree_paths),
        )
        return await self._fetch_and_parse_paths(owner, repo, branch, allowed)

    async def _list_repo_tree(self, owner: str, repo: str, branch: str) -> list[str]:
        """List all file paths via Git Trees API (single request, recursive)."""
        url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}"
        headers = self._headers()
        params = {"recursive": "1"}

        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.get(url, headers=headers, params=params)
            if resp.status_code == 404:
                # fallback: walk default roots only
                paths: list[str] = []
                for root in DEFAULT_INGEST_ROOTS:
                    sub = await self._walk_directory(client, headers, owner, repo, branch, root)
                    paths.extend(sub)
                return paths
            resp.raise_for_status()
            data = resp.json()

        return [
            item["path"]
            for item in data.get("tree", [])
            if item.get("type") == "blob"
        ]

    async def _walk_directory(
        self,
        client: httpx.AsyncClient,
        headers: dict,
        owner: str,
        repo: str,
        branch: str,
        path: str,
    ) -> list[str]:
        paths: list[str] = []
        url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
        resp = await client.get(url, headers=headers, params={"ref": branch})
        if resp.status_code != 200:
            return paths
        items = resp.json()
        if isinstance(items, dict):
            items = [items]
        for item in items:
            if item.get("type") == "dir":
                sub = await self._walk_directory(
                    client, headers, owner, repo, branch, item["path"]
                )
                paths.extend(sub)
            elif item.get("type") == "file":
                paths.append(item["path"])
        return paths

    async def _fetch_paths_incremental(
        self,
        owner: str,
        repo: str,
        branch: str,
        changed_paths: list[str],
    ) -> dict[str, list[Any]]:
        allowed = [p for p in changed_paths if is_allowed_automation_path(p)]
        logger.info("Incremental ingest: %d changed automation paths", len(allowed))
        return await self._fetch_and_parse_paths(owner, repo, branch, allowed)

    async def _fetch_and_parse_paths(
        self,
        owner: str,
        repo: str,
        branch: str,
        paths: list[str],
    ) -> dict[str, list[Any]]:
        results: dict[str, list] = {
            "feature_chunks": [],
            "gherkin_steps": [],
            "cypress_implementations": [],
            "support_utils": [],
        }

        async with httpx.AsyncClient(timeout=60) as client:
            headers = self._headers()
            for path in paths:
                asset_type = classify_automation_path(path)
                if not asset_type:
                    continue
                content = await self._fetch_file_at_path(
                    client, headers, owner, repo, branch, path
                )
                if not content:
                    continue
                self._parse_into_results(results, path, content, asset_type)

        return results

    def _parse_into_results(
        self,
        results: dict[str, list],
        path: str,
        content: str,
        asset_type: str,
    ) -> None:
        if asset_type == "feature_file":
            chunks, steps = self._feature_parser.parse(content, path)
            results["feature_chunks"].extend(chunks)
            results["gherkin_steps"].extend(steps)
        elif asset_type == "step_definition":
            impls = self._cypress_parser.parse_file(content, path)
            results["cypress_implementations"].extend(impls)
        elif asset_type == "support_util":
            impls = self._cypress_parser.parse_file(content, path)
            results["support_utils"].extend(impls)

    async def _fetch_file_at_path(
        self,
        client: httpx.AsyncClient,
        headers: dict,
        owner: str,
        repo: str,
        branch: str,
        path: str,
    ) -> str:
        url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
        resp = await client.get(url, headers=headers, params={"ref": branch})
        if resp.status_code != 200:
            return ""
        data = resp.json()
        if data.get("encoding") == "base64" and data.get("content"):
            return base64.b64decode(data["content"]).decode("utf-8", errors="replace")
        return ""

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
        }

    def to_vector_documents(
        self,
        assets: dict[str, list[Any]],
        repo: str | None = None,
    ) -> dict[CollectionName, list[VectorDocument]]:
        repo_label = repo or self.repo
        docs: dict[CollectionName, list[VectorDocument]] = {
            CollectionName.FEATURE_FILES: [],
            CollectionName.GHERKIN_STEPS: [],
            CollectionName.CYPRESS_IMPLEMENTATIONS: [],
        }
        seen_steps: set[str] = set()

        for chunk in assets.get("feature_chunks", []):
            if not isinstance(chunk, ParsedScenarioChunk):
                continue
            chunk_id = f"ff_{repo_label}_{chunk.source}_{chunk.scenario}".replace(
                "/", "_"
            )
            docs[CollectionName.FEATURE_FILES].append(
                VectorDocument(
                    id=chunk_id,
                    source=DocumentSource.GITHUB,
                    content=chunk.content,
                    metadata={
                        "type": "feature_scenario",
                        "feature": chunk.feature,
                        "scenario": chunk.scenario,
                        "file_path": chunk.source,
                        "tags": chunk.tags,
                        "jira_ids": chunk.jira_ids,
                        "codebeamer_ids": chunk.codebeamer_ids,
                        "scenario_type": chunk.scenario_type,
                        "repo": repo_label,
                        "embedding_kind": "semantic",
                    },
                    tags=chunk.tags + ["feature", "github", chunk.scenario_type],
                )
            )

        for step in assets.get("gherkin_steps", []):
            if not isinstance(step, ParsedGherkinStep):
                continue
            norm = step.normalized_step()
            if norm in seen_steps:
                continue
            seen_steps.add(norm)
            meta = step.to_dict()
            meta["repo"] = repo_label
            meta["embedding_kind"] = "semantic"
            docs[CollectionName.GHERKIN_STEPS].append(
                VectorDocument(
                    id=f"gs_{repo_label}_{norm[:40]}_{hash(norm) & 0xFFFFFFFF:08x}",
                    source=DocumentSource.GITHUB,
                    content=step.step,
                    metadata=meta,
                    tags=step.tags + ["gherkin", step.keyword.lower(), "github"],
                )
            )

        all_cypress = list(assets.get("cypress_implementations", [])) + list(
            assets.get("support_utils", [])
        )
        for impl in all_cypress:
            if not isinstance(impl, ParsedCypressImplementation):
                continue
            meta = impl.to_dict()
            meta["repo"] = repo_label
            meta["embedding_kind"] = "technical"
            embed_text = (
                f"Step: {impl.step_pattern}\n"
                f"Implementation:\n{impl.implementation}\n"
                f"Selectors: {', '.join(impl.selectors)}"
            )
            docs[CollectionName.CYPRESS_IMPLEMENTATIONS].append(
                VectorDocument(
                    id=f"cy_{repo_label}_{hash(impl.step_pattern + impl.source) & 0xFFFFFFFF:08x}",
                    source=DocumentSource.GITHUB,
                    content=embed_text,
                    metadata=meta,
                    tags=["cypress", impl.keyword.lower(), "github"],
                )
            )

        return docs

    @staticmethod
    def _sample_assets() -> dict[str, list[Any]]:
        feature_content = """@authentication @JIRA-PROJ-101
Feature: Login
  As a registered user
  I want to log in
  So that I can access my account

  @smoke
  Scenario: Successful login
    Given I am on the login page
    When user enters valid credentials
    And I click the login button
    Then I should see the dashboard
"""
        parser = FeatureFileParser()
        chunks, steps = parser.parse(feature_content, "features/login.feature")
        cypress_parser = CypressStepParser()
        cypress_impl = cypress_parser.parse_file(
            """import { Given, When, Then } from '@badeball/cypress-cucumber-preprocessor';

Given('I am on the login page', () => {
  cy.visit('/login');
});

When('user enters valid credentials', () => {
  cy.get('#username').type('admin');
  cy.get('#password').type('admin123');
});
""",
            "step-definitions/loginSteps.ts",
        )
        return {
            "feature_chunks": chunks,
            "gherkin_steps": steps,
            "cypress_implementations": cypress_impl,
            "support_utils": [],
        }

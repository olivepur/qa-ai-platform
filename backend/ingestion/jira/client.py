import base64
import logging
from typing import Any

import httpx

from models.schemas import DocumentSource, VectorDocument
from utils.config import get_settings

logger = logging.getLogger(__name__)


class JiraClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.jira_base_url.rstrip("/")
        self.email = settings.jira_email
        self.api_token = settings.jira_api_token
        self.project_key = settings.jira_project_key
        self._auth_header = self._build_auth()

    def _build_auth(self) -> str:
        credentials = f"{self.email}:{self.api_token}"
        encoded = base64.b64encode(credentials.encode()).decode()
        return f"Basic {encoded}"

    @property
    def is_configured(self) -> bool:
        return bool(self.base_url and self.email and self.api_token)

    async def fetch_issues(
        self,
        project_key: str | None = None,
        issue_types: list[str] | None = None,
        max_results: int = 100,
    ) -> list[dict[str, Any]]:
        if not self.is_configured:
            logger.warning("Jira not configured, returning sample data")
            return self._sample_issues()

        project = project_key or self.project_key
        types = issue_types or ["Epic", "Story", "Test", "Task"]
        type_clause = ", ".join(f'"{t}"' for t in types)
        jql = f'project = "{project}" AND issuetype in ({type_clause}) ORDER BY updated DESC'

        url = f"{self.base_url}/rest/api/3/search"
        params = {
            "jql": jql,
            "maxResults": max_results,
            "fields": "summary,description,status,issuetype,comment,customfield_10014",
        }
        headers = {
            "Authorization": self._auth_header,
            "Accept": "application/json",
        }

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.get(url, params=params, headers=headers)
            response.raise_for_status()
            data = response.json()

        issues = []
        for issue in data.get("issues", []):
            fields = issue.get("fields", {})
            acceptance = fields.get("customfield_10014") or ""
            comments_text = self._extract_comments(fields.get("comment", {}))
            issues.append(
                {
                    "id": issue["key"],
                    "title": fields.get("summary", ""),
                    "description": self._extract_description(fields.get("description")),
                    "status": fields.get("status", {}).get("name", ""),
                    "type": fields.get("issuetype", {}).get("name", ""),
                    "acceptance_criteria": acceptance,
                    "comments": comments_text,
                }
            )
        return issues

    def _extract_description(self, desc: Any) -> str:
        if desc is None:
            return ""
        if isinstance(desc, str):
            return desc
        if isinstance(desc, dict):
            content = desc.get("content", [])
            return self._adf_to_text(content)
        return str(desc)

    def _adf_to_text(self, content: list) -> str:
        parts = []
        for block in content:
            if block.get("type") == "paragraph":
                for item in block.get("content", []):
                    if item.get("type") == "text":
                        parts.append(item.get("text", ""))
        return "\n".join(parts)

    def _extract_comments(self, comment_data: dict) -> str:
        comments = comment_data.get("comments", [])
        texts = []
        for c in comments[:10]:
            body = c.get("body", "")
            if isinstance(body, dict):
                texts.append(self._adf_to_text(body.get("content", [])))
            else:
                texts.append(str(body))
        return "\n---\n".join(texts)

    def to_vector_documents(self, issues: list[dict]) -> list[VectorDocument]:
        documents = []
        for issue in issues:
            content_parts = [
                f"Title: {issue['title']}",
                f"Type: {issue['type']}",
                f"Status: {issue['status']}",
            ]
            if issue.get("description"):
                content_parts.append(f"Description:\n{issue['description']}")
            if issue.get("acceptance_criteria"):
                content_parts.append(
                    f"Acceptance Criteria:\n{issue['acceptance_criteria']}"
                )
            if issue.get("comments"):
                content_parts.append(f"Comments:\n{issue['comments']}")

            documents.append(
                VectorDocument(
                    id=f"jira_{issue['id']}",
                    source=DocumentSource.JIRA,
                    content="\n\n".join(content_parts),
                    metadata={
                        "external_id": issue["id"],
                        "title": issue["title"],
                        "type": issue["type"],
                        "status": issue["status"],
                    },
                    tags=[issue["type"].lower(), "jira", issue["status"].lower()],
                )
            )
        return documents

    @staticmethod
    def _sample_issues() -> list[dict]:
        return [
            {
                "id": "PROJ-101",
                "title": "User can log in with valid credentials",
                "description": "As a user, I want to log in so that I can access my dashboard.",
                "status": "In Progress",
                "type": "Story",
                "acceptance_criteria": "Given valid credentials\nWhen user submits login\nThen dashboard is displayed",
                "comments": "Use existing login step definitions",
            },
            {
                "id": "PROJ-102",
                "title": "Verify password reset flow",
                "description": "Test the complete password reset workflow.",
                "status": "To Do",
                "type": "Test",
                "acceptance_criteria": "User receives reset email\nUser can set new password",
                "comments": "",
            },
        ]

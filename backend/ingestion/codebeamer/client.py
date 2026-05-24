import logging
from typing import Any

import httpx

from models.schemas import DocumentSource, VectorDocument
from utils.config import get_settings

logger = logging.getLogger(__name__)


class CodebeamerClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.codebeamer_base_url.rstrip("/")
        self.username = settings.codebeamer_username
        self.password = settings.codebeamer_password
        self.project_id = settings.codebeamer_project_id

    @property
    def is_configured(self) -> bool:
        return bool(self.base_url and self.username and self.password)

    async def fetch_items(
        self,
        project_id: str | None = None,
        item_types: list[str] | None = None,
        max_results: int = 100,
    ) -> list[dict[str, Any]]:
        if not self.is_configured:
            logger.warning("Codebeamer not configured, returning sample data")
            return self._sample_items()

        project = project_id or self.project_id
        url = f"{self.base_url}/api/v3/projects/{project}/items"
        params = {"page": 1, "pageSize": max_results}
        auth = (self.username, self.password)

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.get(url, params=params, auth=auth)
            response.raise_for_status()
            data = response.json()

        items = []
        for item in data.get("items", data.get("itemRefs", []))[:max_results]:
            items.append(self._normalize_item(item))
        return items

    def _normalize_item(self, item: dict) -> dict:
        return {
            "id": str(item.get("id", item.get("itemId", ""))),
            "title": item.get("name", item.get("summary", "")),
            "description": item.get("description", ""),
            "type": item.get("typeName", item.get("type", "Requirement")),
            "status": item.get("status", {}).get("name", "Unknown")
            if isinstance(item.get("status"), dict)
            else str(item.get("status", "Unknown")),
            "relationships": item.get("relations", []),
        }

    def to_vector_documents(self, items: list[dict]) -> list[VectorDocument]:
        documents = []
        for item in items:
            rel_text = ""
            if item.get("relationships"):
                rel_text = f"Relationships: {item['relationships']}"

            content = "\n\n".join(
                filter(
                    None,
                    [
                        f"Title: {item['title']}",
                        f"Type: {item['type']}",
                        f"Status: {item['status']}",
                        f"Description:\n{item['description']}" if item.get("description") else "",
                        rel_text,
                    ],
                )
            )
            documents.append(
                VectorDocument(
                    id=f"codebeamer_{item['id']}",
                    source=DocumentSource.CODEBEAMER,
                    content=content,
                    metadata={
                        "external_id": item["id"],
                        "title": item["title"],
                        "type": item["type"],
                        "status": item["status"],
                    },
                    tags=[item["type"].lower().replace(" ", "_"), "codebeamer"],
                )
            )
        return documents

    @staticmethod
    def _sample_items() -> list[dict]:
        return [
            {
                "id": "CB-5001",
                "title": "System shall validate user input on registration",
                "description": "All registration fields must be validated before submission.",
                "type": "Requirement",
                "status": "Approved",
                "relationships": [{"type": "verified_by", "target": "TC-5001"}],
            },
            {
                "id": "CB-5002",
                "title": "TC-5001 Registration validation test",
                "description": "Verify all registration field validations.",
                "type": "Test Case",
                "status": "Ready",
                "relationships": [{"type": "verifies", "target": "CB-5001"}],
            },
        ]

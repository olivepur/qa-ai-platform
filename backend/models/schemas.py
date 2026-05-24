from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DocumentSource(str, Enum):
    JIRA = "jira"
    CODEBEAMER = "codebeamer"
    GITHUB = "github"
    LOCAL = "local"


class CollectionName(str, Enum):
    REQUIREMENTS = "requirements"
    GHERKIN_STEPS = "gherkin_steps"
    CYPRESS_IMPLEMENTATIONS = "cypress_implementations"
    FEATURE_FILES = "feature_files"


class VectorDocument(BaseModel):
    id: str
    source: DocumentSource
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)


class IngestJiraRequest(BaseModel):
    project_key: str | None = None
    issue_types: list[str] = Field(
        default_factory=lambda: ["Epic", "Story", "Test", "Task"]
    )
    max_results: int = 100


class IngestCodebeamerRequest(BaseModel):
    project_id: str | None = None
    item_types: list[str] = Field(
        default_factory=lambda: ["Requirement", "Test Case"]
    )
    max_results: int = 100


class IngestGitHubRequest(BaseModel):
    """Index external test-automation repo (selective paths only)."""
    owner: str | None = None
    repo: str | None = None
    branch: str | None = None
    changed_paths: list[str] | None = Field(
        default=None,
        description="Incremental mode: only re-index these repo-relative paths",
    )


class IngestLocalRequest(BaseModel):
    collection: CollectionName
    tags: list[str] = Field(default_factory=list)


class IngestResponse(BaseModel):
    success: bool
    documents_indexed: int
    duplicates_skipped: int
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class RAGQueryRequest(BaseModel):
    query: str
    collection: CollectionName | None = None
    top_k: int = 10
    source: DocumentSource | None = None
    tags: list[str] = Field(default_factory=list)
    metadata_filter: dict[str, Any] = Field(default_factory=dict)


class RAGQueryResult(BaseModel):
    id: str
    source: str
    content: str
    score: float
    metadata: dict[str, Any]
    tags: list[str]


class RAGQueryResponse(BaseModel):
    query: str
    results: list[RAGQueryResult]
    total: int


class GenerateGherkinRequest(BaseModel):
    requirement: str
    requirement_id: str | None = None
    include_context: bool = True
    top_k_steps: int = 15


class ReusableStep(BaseModel):
    step_text: str
    score: float
    source: str
    feature: str | None = None
    scenario: str | None = None
    file_path: str | None = None
    tags: list[str] = Field(default_factory=list)
    cypress_implementation: str | None = None
    cypress_source: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReuseSuggestRequest(BaseModel):
    requirement: str
    top_k: int = 15
    min_score: float = 0.5


class ReuseSuggestResponse(BaseModel):
    requirement: str
    reusable_steps: list[ReusableStep]
    total_candidates: int
    reuse_ratio: float = Field(
        description="Estimated fraction of behavior covered by existing steps (0-1)"
    )


class TraceabilityNode(BaseModel):
    id: str
    label: str
    type: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class TraceabilityEdge(BaseModel):
    source: str
    target: str
    relation: str


class TraceabilityGraph(BaseModel):
    requirement_id: str | None
    nodes: list[TraceabilityNode]
    edges: list[TraceabilityEdge]


class GenerateGherkinResponse(BaseModel):
    requirement: str
    reusable_steps: list[ReusableStep]
    missing_steps: list[str]
    generated_feature: str
    context_used: int
    traceability: TraceabilityGraph | None = None


class GenerateCypressRequest(BaseModel):
    gherkin_steps: list[str]
    requirement: str | None = None
    existing_patterns: bool = True


class CypressSnippet(BaseModel):
    step_pattern: str
    implementation: str
    reusable: bool = True


class GenerateCypressResponse(BaseModel):
    implementations: list[CypressSnippet]
    full_code: str
    reusable_snippets: list[str]


class RequirementItem(BaseModel):
    id: str
    external_id: str
    title: str
    description: str | None = None
    source: DocumentSource
    status: str | None = None
    acceptance_criteria: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None


class GherkinStepItem(BaseModel):
    id: str
    step_text: str
    step_type: str | None = None
    file_path: str | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DashboardStats(BaseModel):
    requirements_count: int
    gherkin_steps_count: int
    cypress_implementations_count: int
    cypress_steps_count: int  # legacy alias for frontend
    feature_files_count: int
    total_indexed: int
    last_ingestion: datetime | None = None


class HealthResponse(BaseModel):
    status: str
    environment: str
    postgres: str
    qdrant: str
    openai_configured: bool

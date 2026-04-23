from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


Confidence = Literal["high", "medium", "low"]
SourceType = Literal["document", "code", "issue", "pull_request"]
QueryType = Literal[
    "document_qa",
    "repository_summary",
    "recent_changes",
    "code_location",
    "onboarding",
    "indexed_sources",
]
PipelineStepStatus = Literal["completed", "skipped", "pending"]


class RepositoryConfig(BaseModel):
    repo_name: str
    branch: str
    repo_url: str
    docs_paths: list[str]
    code_paths: list[str]
    include_pull_requests: bool = True
    include_issues: bool = True


class RepositoryConnectRequest(BaseModel):
    repo_url: str = Field(min_length=1, max_length=500)
    branch: str | None = Field(default=None, min_length=1, max_length=200)


class RepositoryBranchesRequest(BaseModel):
    repo_url: str = Field(min_length=1, max_length=500)


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    repo_name: str | None = None


class SourceItem(BaseModel):
    title: str
    path: str
    source_type: SourceType


class RelatedItem(BaseModel):
    id: str
    title: str
    url: str


class PipelineStep(BaseModel):
    key: str
    label: str
    status: PipelineStepStatus
    detail: str


class AssistantResponse(BaseModel):
    answer: str
    sources: list[SourceItem]
    related_files: list[str]
    related_prs: list[RelatedItem]
    related_issues: list[RelatedItem]
    related_commits: list[RelatedItem] = Field(default_factory=list)
    confidence: Confidence
    query_type: QueryType
    pipeline_trace: list[PipelineStep]


class ModuleSummary(BaseModel):
    name: str
    description: str


class OverviewResponse(BaseModel):
    project_name: str
    repository: str
    indexing_status: str
    indexed_targets: list[str]
    core_modules: list[ModuleSummary]
    sample_questions: list[str]
    repository_config: RepositoryConfig


class IndexingTarget(BaseModel):
    path: str
    source_type: Literal["document", "code"]
    chunk_count: int


class BranchInfo(BaseModel):
    name: str
    protected: bool = False


class RepositoryBranchesResponse(BaseModel):
    repo_name: str
    repo_url: str
    branches: list[BranchInfo]


class IndexingStatusResponse(BaseModel):
    repo_name: str
    branch: str
    status: str
    last_synced_at: str
    vector_store: str
    embedding_model: str
    total_chunks: int
    targets: list[IndexingTarget]


class QueryPlanResponse(BaseModel):
    question: str
    query_type: QueryType
    use_document_search: bool
    use_github_mcp: bool
    use_code_lookup: bool
    use_onboarding_hint: bool
    pipeline_trace: list[PipelineStep]


class HealthResponse(BaseModel):
    status: str
    project_name: str


class RelatedLink(BaseModel):
    label: str
    url: HttpUrl | str


class RepositoryDocument(BaseModel):
    path: str
    title: str
    content: str
    source_type: Literal["document", "code"] = "document"
    section_title: str | None = None


class DocumentChunk(BaseModel):
    chunk_id: str
    path: str
    title: str
    content: str
    source_type: Literal["document", "code"] = "document"
    section_title: str | None = None


class RepositoryIndex(BaseModel):
    repo_name: str
    branch: str
    docs_paths: list[str]
    chunks: list[DocumentChunk]
    indexed_at: str


class RepositoryConnectionState(BaseModel):
    connected: bool
    message: str

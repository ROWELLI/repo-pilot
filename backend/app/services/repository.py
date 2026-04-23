from datetime import datetime, timezone

from app.schemas import (
    IndexingStatusResponse,
    IndexingTarget,
    RepositoryConfig,
    RepositoryIndex,
)
from app.services.github_docs import ingest_repository_documents
from app.services.github_repo import build_default_repository, parse_github_repository

_active_repository: RepositoryConfig = build_default_repository()
_active_index: RepositoryIndex | None = None


def get_repository_config() -> RepositoryConfig:
    return _active_repository


def get_repository_index() -> RepositoryIndex:
    global _active_index
    if _active_index is None:
        return build_empty_index(_active_repository)
    return _active_index


def connect_repository(repo_url: str, branch: str | None = None) -> RepositoryConfig:
    global _active_repository, _active_index
    repository = parse_github_repository(repo_url, branch)
    repository_index = ingest_repository_documents(repository)
    repository.docs_paths = repository_index.docs_paths
    _active_repository = repository
    _active_index = repository_index
    return _active_repository


def get_indexing_status() -> IndexingStatusResponse:
    repository = get_repository_config()
    repository_index = get_repository_index()
    targets = build_indexing_targets(repository_index)
    is_connected = _active_index is not None

    return IndexingStatusResponse(
        repo_name=repository.repo_name,
        branch=repository.branch,
        status="indexed_from_github_docs" if is_connected else "awaiting_repository_connection",
        last_synced_at=repository_index.indexed_at,
        vector_store="In-memory chunk index" if is_connected else "Not initialized",
        embedding_model="Lexical chunk matcher" if is_connected else "Not initialized",
        total_chunks=sum(target.chunk_count for target in targets),
        targets=targets,
    )


def build_indexing_targets(repository_index: RepositoryIndex) -> list[IndexingTarget]:
    grouped: dict[str, int] = {}
    for chunk in repository_index.chunks:
        grouped[chunk.path] = grouped.get(chunk.path, 0) + 1

    document_targets = [
        IndexingTarget(path=path, source_type="document", chunk_count=count)
        for path, count in sorted(grouped.items())
    ]

    return document_targets


def build_empty_index(repository: RepositoryConfig) -> RepositoryIndex:
    return RepositoryIndex(
        repo_name=repository.repo_name,
        branch=repository.branch,
        docs_paths=repository.docs_paths,
        chunks=[],
        indexed_at=datetime.now(timezone.utc).isoformat(),
    )

from app.schemas import ModuleSummary, OverviewResponse, RelatedItem
from app.services.repository import get_repository_config, get_repository_index


def build_overview() -> OverviewResponse:
    repository = get_repository_config()
    repository_index = get_repository_index()
    has_index = len(repository_index.chunks) > 0

    return OverviewResponse(
        project_name="GitHub MCP Based Dev Docs Assistant",
        repository=repository.repo_name,
        indexing_status=(
            f"{len(repository_index.docs_paths)} documents indexed from GitHub"
            if has_index
            else "No repository connected yet. Connect a GitHub repo to start indexing."
        ),
        indexed_targets=repository_index.docs_paths,
        core_modules=[
            ModuleSummary(
                name="Ingestion Module",
                description="Collect README/docs files from GitHub and normalize them.",
            ),
            ModuleSummary(
                name="Chunk Index",
                description="Split fetched documents into searchable text chunks in memory.",
            ),
            ModuleSummary(
                name="Retriever Module",
                description="Rank chunk matches for each question and keep source attribution.",
            ),
            ModuleSummary(
                name="GitHub MCP Client",
                description="Reserved for live PR, issue, branch, and file lookups.",
            ),
            ModuleSummary(
                name="LLM Service",
                description="Synthesize grounded answers from retrieved evidence.",
            ),
        ],
        sample_questions=[
            "이 프로젝트 실행 방법이 뭐야?",
            "문서 구조를 요약해줘",
            "처음 기여하려면 어떤 문서부터 보면 돼?",
            "설치 관련 안내가 README에 있어?",
        ],
        repository_config=repository,
    )


def related_prs() -> list[RelatedItem]:
    return [
        RelatedItem(
            id="31",
            title="Add source attribution response shape",
            url="https://github.com/example/repo/pull/31",
        )
    ]


def related_issues() -> list[RelatedItem]:
    return [
        RelatedItem(
            id="12",
            title="Support onboarding question flow",
            url="https://github.com/example/repo/issues/12",
        )
    ]

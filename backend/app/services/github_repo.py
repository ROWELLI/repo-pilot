from urllib.parse import urlparse

from app.config import settings
from app.schemas import RepositoryConfig


DEFAULT_DOC_PATHS = ["README.md", "docs/", "CONTRIBUTING.md"]
DEFAULT_CODE_PATHS = ["src/", "lib/", "packages/", "apps/"]


def build_default_repository() -> RepositoryConfig:
    return RepositoryConfig(
        repo_name=settings.repository,
        branch=settings.default_branch,
        repo_url=f"https://github.com/{settings.repository}",
        docs_paths=DEFAULT_DOC_PATHS,
        code_paths=["backend/app/", "frontend/src/"],
        include_pull_requests=True,
        include_issues=True,
    )


def parse_github_repository(repo_url: str, branch_override: str | None = None) -> RepositoryConfig:
    parsed = urlparse(repo_url.strip())
    parts = [part for part in parsed.path.split("/") if part]

    if parsed.netloc not in {"github.com", "www.github.com"} or len(parts) < 2:
        raise ValueError("GitHub repository URL format is invalid.")

    owner, repo = parts[0], parts[1]
    branch = settings.default_branch

    if len(parts) >= 4 and parts[2] == "tree":
        branch = "/".join(parts[3:])

    if branch_override and branch_override.strip():
        branch = branch_override.strip()

    repo_name = f"{owner}/{repo}"
    code_paths = infer_code_paths(repo)

    return RepositoryConfig(
        repo_name=repo_name,
        branch=branch,
        repo_url=f"https://github.com/{repo_name}",
        docs_paths=DEFAULT_DOC_PATHS,
        code_paths=code_paths,
        include_pull_requests=True,
        include_issues=True,
    )


def infer_code_paths(repo: str) -> list[str]:
    normalized = repo.lower()

    if any(keyword in normalized for keyword in ["web", "frontend", "site"]):
        return ["src/", "public/", "examples/"]
    if any(keyword in normalized for keyword in ["api", "server", "backend"]):
        return ["app/", "src/", "tests/"]
    return DEFAULT_CODE_PATHS

from app.config import settings
from app.schemas import BranchInfo, RepositoryBranchesResponse
from app.services.github_docs import fetch_json
from app.services.github_repo import parse_github_repository


def fetch_repository_branches(repo_url: str) -> RepositoryBranchesResponse:
    repository = parse_github_repository(repo_url)
    endpoint = f"{settings.github_api_base_url}/repos/{repository.repo_name}/branches?per_page=100"
    payload = fetch_json(endpoint)

    if not isinstance(payload, list):
        raise ValueError("Unexpected response received from GitHub.")

    branches = [
        BranchInfo(name=item["name"], protected=bool(item.get("protected", False)))
        for item in payload
        if isinstance(item, dict) and "name" in item
    ]

    if not branches:
        raise ValueError("No branches were returned for this repository.")

    return RepositoryBranchesResponse(
        repo_name=repository.repo_name,
        repo_url=repository.repo_url,
        branches=branches,
    )

from app.config import settings
from app.schemas import RelatedItem
from app.services.github_docs import fetch_json


def fetch_recent_pull_requests(repo_name: str, limit: int = 5) -> list[RelatedItem]:
    endpoint = (
        f"{settings.github_api_base_url}/repos/{repo_name}/pulls"
        f"?state=all&sort=updated&direction=desc&per_page={limit}"
    )
    payload = safe_fetch_list(endpoint)
    return [
        RelatedItem(
            id=str(item.get("number", "")),
            title=str(item.get("title", "")),
            url=str(item.get("html_url", "")),
        )
        for item in payload
        if isinstance(item, dict)
    ]


def fetch_recent_issues(repo_name: str, limit: int = 5) -> list[RelatedItem]:
    endpoint = (
        f"{settings.github_api_base_url}/repos/{repo_name}/issues"
        f"?state=all&sort=updated&direction=desc&per_page={limit}"
    )
    payload = safe_fetch_list(endpoint)
    issues = [item for item in payload if isinstance(item, dict) and "pull_request" not in item]
    return [
        RelatedItem(
            id=str(item.get("number", "")),
            title=str(item.get("title", "")),
            url=str(item.get("html_url", "")),
        )
        for item in issues[:limit]
    ]


def fetch_recent_commits(repo_name: str, branch: str, limit: int = 5) -> list[RelatedItem]:
    endpoint = f"{settings.github_api_base_url}/repos/{repo_name}/commits?sha={branch}&per_page={limit}"
    payload = safe_fetch_list(endpoint)
    commits: list[RelatedItem] = []

    for item in payload:
        if not isinstance(item, dict):
            continue

        sha = str(item.get("sha", ""))
        commit = item.get("commit", {})
        message = ""
        if isinstance(commit, dict):
            message = str(commit.get("message", "")).splitlines()[0]

        commits.append(
            RelatedItem(
                id=sha[:7],
                title=message,
                url=str(item.get("html_url", "")),
            )
        )

    return commits


def safe_fetch_list(endpoint: str) -> list:
    try:
        payload = fetch_json(endpoint)
    except ValueError:
        return []

    return payload if isinstance(payload, list) else []


def format_github_context(
    pull_requests: list[RelatedItem],
    issues: list[RelatedItem],
    commits: list[RelatedItem],
) -> str:
    sections: list[str] = []

    if pull_requests:
        sections.append("Pull requests:\n" + "\n".join(format_item("PR", item) for item in pull_requests))

    if issues:
        sections.append("Issues:\n" + "\n".join(format_item("Issue", item) for item in issues))

    if commits:
        sections.append("Commits:\n" + "\n".join(format_item("Commit", item) for item in commits))

    return "\n\n".join(sections)


def format_item(prefix: str, item: RelatedItem) -> str:
    return f"- {prefix} {item.id}: {item.title} ({item.url})"

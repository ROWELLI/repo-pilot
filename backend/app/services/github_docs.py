import base64
import json
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from app.config import settings
from app.schemas import RepositoryConfig, RepositoryDocument, RepositoryIndex
from app.services.text_processing import chunk_document

DOC_EXTENSIONS = (".md", ".mdx", ".txt", ".rst")
ROOT_DOC_NAMES = {"README.md", "README.MD", "CONTRIBUTING.md", "CONTRIBUTING.MD"}
CODE_EXTENSIONS = (".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".go", ".rs", ".sh")
IMPORTANT_FILENAMES = {
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
    "makefile",
    "manage.py",
    "main.py",
    "app.py",
    "server.py",
    "vite.config.ts",
}


def ingest_repository_documents(repository: RepositoryConfig) -> RepositoryIndex:
    if not repository.branch.strip() or repository.branch == "main":
        repository.branch = resolve_branch_or_default(repository.repo_name, repository.branch)

    tree = fetch_repository_tree(repository.repo_name, repository.branch)
    selected_files = select_repository_files(repository, tree)

    if not selected_files:
        raise ValueError(
            "No relevant docs or code files were found. Check the branch name, or connect a repository that contains README, docs, package.json, requirements.txt, Dockerfile, or entrypoint code files."
        )

    documents = [
        fetch_document(repository.repo_name, repository.branch, item["path"], item["source_type"])
        for item in selected_files
    ]
    chunks = [chunk for document in documents for chunk in chunk_document(document)]

    if not chunks:
        raise ValueError(
            "Repository files were fetched, but no searchable text chunks were created. The selected files may be empty or unsupported."
        )

    return RepositoryIndex(
        repo_name=repository.repo_name,
        branch=repository.branch,
        docs_paths=[item["path"] for item in selected_files],
        chunks=chunks,
        indexed_at=datetime.now(timezone.utc).isoformat(),
    )


def resolve_branch_or_default(repo_name: str, branch: str) -> str:
    if not branch.strip():
        return fetch_default_branch(repo_name)
    try:
        fetch_branch_tree_sha(repo_name, branch)
        return branch
    except ValueError:
        return fetch_default_branch(repo_name)



def fetch_repository_tree(repo_name: str, branch: str) -> list[dict]:
    tree_sha = fetch_branch_tree_sha(repo_name, branch)
    endpoint = f"{settings.github_api_base_url}/repos/{repo_name}/git/trees/{quote(tree_sha, safe='')}?recursive=1"
    payload = fetch_json(endpoint)

    if not isinstance(payload, dict) or not isinstance(payload.get("tree"), list):
        raise ValueError(
            f"Could not read the repository tree from GitHub. Check that branch '{branch}' exists in '{repo_name}'."
        )

    return [item for item in payload["tree"] if isinstance(item, dict)]


def fetch_branch_tree_sha(repo_name: str, branch: str) -> str:
    endpoint = f"{settings.github_api_base_url}/repos/{repo_name}/branches/{quote(branch, safe='')}"
    payload = fetch_json(endpoint)

    if not isinstance(payload, dict):
        raise ValueError(f"Could not read branch '{branch}' from GitHub.")

    commit = payload.get("commit")
    if not isinstance(commit, dict):
        raise ValueError(f"Could not read commit metadata for branch '{branch}'.")

    nested_commit = commit.get("commit")
    if isinstance(nested_commit, dict):
        tree = nested_commit.get("tree")
        if isinstance(tree, dict) and isinstance(tree.get("sha"), str):
            return tree["sha"]

    commit_sha = commit.get("sha")
    if isinstance(commit_sha, str):
        return commit_sha

    raise ValueError(f"Could not determine tree SHA for branch '{branch}'.")


def fetch_default_branch(repo_name: str) -> str:
    endpoint = f"{settings.github_api_base_url}/repos/{repo_name}"
    payload = fetch_json(endpoint)

    if not isinstance(payload, dict) or not isinstance(payload.get("default_branch"), str):
        raise ValueError("Could not determine the repository default branch from GitHub.")

    return payload["default_branch"]


def select_repository_files(repository: RepositoryConfig, tree: list[dict]) -> list[dict[str, str]]:
    selected: list[dict[str, str]] = []

    for item in tree:
        if item.get("type") != "blob":
            continue

        path = str(item.get("path", ""))
        normalized = path.lower()
        filename = path.split("/")[-1].lower()

        if path in ROOT_DOC_NAMES or normalized.startswith("docs/") and normalized.endswith(DOC_EXTENSIONS):
            selected.append({"path": path, "source_type": "document"})
            continue

        if normalized.startswith("doc/") and normalized.endswith(DOC_EXTENSIONS):
            selected.append({"path": path, "source_type": "document"})
            continue

        if filename in IMPORTANT_FILENAMES:
            source_type = "code" if filename not in {"requirements.txt"} else "document"
            selected.append({"path": path, "source_type": source_type})
            continue

        if any(normalized.startswith(prefix.lower()) for prefix in repository.code_paths):
            if normalized.endswith(CODE_EXTENSIONS) and looks_like_entry_or_runtime_file(filename):
                selected.append({"path": path, "source_type": "code"})

    unique_items: list[dict[str, str]] = []
    seen_paths: set[str] = set()
    for item in sorted(selected, key=lambda entry: entry["path"]):
        if item["path"] in seen_paths:
            continue
        seen_paths.add(item["path"])
        unique_items.append(item)
    return unique_items[:60]


def fetch_document(repo_name: str, branch: str, path: str, source_type: str) -> RepositoryDocument:
    endpoint = (
        f"{settings.github_api_base_url}/repos/{repo_name}/contents/{quote(path, safe='/')}"
        f"?ref={quote(branch, safe='')}"
    )
    payload = fetch_json(endpoint)

    if not isinstance(payload, dict):
        raise ValueError(f"Could not read document metadata for {path}.")

    encoded = payload.get("content")
    if not isinstance(encoded, str):
        raise ValueError(f"Could not read content for {path}.")

    content = base64.b64decode(encoded).decode("utf-8", errors="ignore")
    title = path.split("/")[-1]
    return RepositoryDocument(path=path, title=title, content=content, source_type=source_type)


def fetch_json(url: str) -> dict | list:
    request = Request(url, headers=build_headers())

    try:
        with urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        detail = read_error_detail(error)
        if error.code == 404:
            raise ValueError(
                "Repository resource was not found on GitHub. Check the repository URL and branch name."
            ) from error
        if error.code == 403:
            raise ValueError(
                "GitHub API rate limit exceeded or access denied. Add GITHUB_TOKEN to backend/.env and restart the server."
            ) from error
        raise ValueError(f"GitHub API request failed with status {error.code}: {detail}") from error
    except URLError as error:
        raise ValueError("Could not reach the GitHub API.") from error


def build_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "repo-pilot-dev-docs-assistant",
    }

    if settings.github_token:
        headers["Authorization"] = f"Bearer {settings.github_token}"

    return headers


def read_error_detail(error: HTTPError) -> str:
    try:
        body = error.read().decode("utf-8", errors="ignore")
        payload = json.loads(body)
        if isinstance(payload, dict) and isinstance(payload.get("message"), str):
            return payload["message"]
        return body[:300] if body else error.reason
    except Exception:
        return str(error.reason)


def looks_like_entry_or_runtime_file(filename: str) -> bool:
    entry_keywords = (
        "main",
        "app",
        "server",
        "index",
        "run",
        "start",
        "config",
        "settings",
        "manage",
    )
    return any(keyword in filename for keyword in entry_keywords)

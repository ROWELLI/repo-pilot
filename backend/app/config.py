import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel

BACKEND_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_ROOT / ".env")


class Settings(BaseModel):
    project_name: str = "GitHub MCP Based Dev Docs Assistant"
    api_prefix: str = "/api"
    repository: str = "owner/repo-pilot"
    default_branch: str = "main"
    github_api_base_url: str = "https://api.github.com"
    github_token: str | None = os.getenv("GITHUB_TOKEN")
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")


settings = Settings()

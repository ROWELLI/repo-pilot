from fastapi import APIRouter, HTTPException

from app.config import settings
from app.schemas import (
    RepositoryBranchesRequest,
    RepositoryBranchesResponse,
    HealthResponse,
    IndexingStatusResponse,
    OverviewResponse,
    RepositoryConfig,
    RepositoryConnectRequest,
)
from app.services.github_api import fetch_repository_branches
from app.services.mock_data import build_overview
from app.services.repository import connect_repository, get_indexing_status, get_repository_config

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(status="ok", project_name=settings.project_name)


@router.get("/overview", response_model=OverviewResponse)
def get_overview() -> OverviewResponse:
    try:
        return build_overview()
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/repository/config", response_model=RepositoryConfig)
def repository_config() -> RepositoryConfig:
    return get_repository_config()


@router.post("/repository/connect", response_model=RepositoryConfig)
def repository_connect(payload: RepositoryConnectRequest) -> RepositoryConfig:
    try:
        return connect_repository(payload.repo_url, payload.branch)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/repository/branches", response_model=RepositoryBranchesResponse)
def repository_branches(payload: RepositoryBranchesRequest) -> RepositoryBranchesResponse:
    try:
        return fetch_repository_branches(payload.repo_url)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/indexing/status", response_model=IndexingStatusResponse)
def indexing_status() -> IndexingStatusResponse:
    try:
        return get_indexing_status()
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

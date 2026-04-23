from fastapi import APIRouter, HTTPException

from app.schemas import AssistantResponse, QueryPlanResponse, QueryRequest
from app.services.assistant import answer_question
from app.services.planner import build_query_plan

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/query", response_model=AssistantResponse)
def query_assistant(payload: QueryRequest) -> AssistantResponse:
    try:
        return answer_question(payload.question)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.post("/plan", response_model=QueryPlanResponse)
def query_plan(payload: QueryRequest) -> QueryPlanResponse:
    return build_query_plan(payload.question)

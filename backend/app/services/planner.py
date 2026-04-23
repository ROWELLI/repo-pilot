from app.schemas import QueryPlanResponse
from app.services.classifier import classify_query
from app.services.pipeline import build_pipeline_trace


def build_query_plan(question: str) -> QueryPlanResponse:
    query_type = classify_query(question)

    return QueryPlanResponse(
        question=question,
        query_type=query_type,
        use_document_search=True,
        use_github_mcp=query_type in {"recent_changes", "onboarding"},
        use_code_lookup=query_type == "code_location",
        use_onboarding_hint=query_type == "onboarding",
        pipeline_trace=build_pipeline_trace(query_type),
    )

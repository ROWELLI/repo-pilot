from app.schemas import PipelineStep, QueryType


def build_pipeline_trace(query_type: QueryType) -> list[PipelineStep]:
    uses_github_context = query_type in {"recent_changes", "onboarding", "code_location"}
    uses_code_lookup = query_type == "code_location"

    return [
        PipelineStep(
            key="classify_query",
            label="Classify Query",
            status="completed",
            detail=f"Question classified as {query_type}.",
        ),
        PipelineStep(
            key="retrieve_docs",
            label="Retrieve Docs",
            status="completed",
            detail="Repository docs selected from indexed document targets.",
        ),
        PipelineStep(
            key="lookup_code",
            label="Lookup Code",
            status="completed" if uses_code_lookup else "skipped",
            detail=(
                "Relevant code paths and implementation files were added."
                if uses_code_lookup
                else "Code lookup was not required for this question type."
            ),
        ),
        PipelineStep(
            key="lookup_github_context",
            label="Lookup GitHub Context",
            status="completed" if uses_github_context else "skipped",
            detail=(
                "Recent PR, issue, and commit context was fetched from GitHub."
                if uses_github_context
                else "Dynamic repository context was not required."
            ),
        ),
        PipelineStep(
            key="synthesize_answer",
            label="Synthesize Answer",
            status="completed",
            detail="Grounded response assembled with sources and related items.",
        ),
    ]

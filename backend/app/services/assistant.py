from app.schemas import AssistantResponse
from app.services.rag_graph import run_rag_graph


def answer_question(question: str) -> AssistantResponse:
    return run_rag_graph(question)

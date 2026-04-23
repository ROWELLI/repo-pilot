from app.config import settings
from app.schemas import DocumentChunk

try:
    from openai import OpenAI

    HAS_OPENAI = True
except ModuleNotFoundError:
    OpenAI = None
    HAS_OPENAI = False


GROUNDING_INSTRUCTIONS = """
You are a repository documentation assistant.
Answer in Korean Markdown.
Use only the provided evidence.
Do not guess, infer hidden facts, or use outside knowledge.
If the evidence is insufficient, say exactly that the repository evidence is insufficient.
When answering, include:
1. A concise answer under "## 답변"
2. Relevant commands or steps when present
3. A short "## 근거" section listing the source file/section names
Keep the answer practical and developer-focused.
"""


def synthesize_with_llm(
    repo_name: str,
    question: str,
    query_type: str,
    chunks: list[DocumentChunk],
    github_context: str = "",
) -> str | None:
    if not can_use_openai():
        return None

    evidence = build_evidence_context(chunks)
    client = OpenAI(api_key=settings.openai_api_key)

    try:
        response = client.responses.create(
            model=settings.openai_model,
            instructions=GROUNDING_INSTRUCTIONS.strip(),
            input=(
                f"Repository: {repo_name}\n"
                f"Query type: {query_type}\n"
                f"User question: {question}\n\n"
                f"Document/code evidence:\n{evidence}\n\n"
                f"GitHub context:\n{github_context or 'No GitHub PR/issue/commit context was fetched.'}"
            ),
            max_output_tokens=900,
        )
    except Exception:
        return None

    output_text = getattr(response, "output_text", None)
    if isinstance(output_text, str) and output_text.strip():
        return output_text.strip()

    return None


def can_use_openai() -> bool:
    return HAS_OPENAI and OpenAI is not None and bool(settings.openai_api_key)


def build_evidence_context(chunks: list[DocumentChunk]) -> str:
    blocks: list[str] = []

    for index, chunk in enumerate(chunks, start=1):
        section = f" > {chunk.section_title}" if chunk.section_title else ""
        blocks.append(
            "\n".join(
                [
                    f"[{index}] {chunk.path}{section}",
                    f"source_type: {chunk.source_type}",
                    "content:",
                    chunk.content[:1800],
                ]
            )
        )

    return "\n\n---\n\n".join(blocks)

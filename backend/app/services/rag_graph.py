import re
from typing import TypedDict

try:
    from langgraph.graph import END, START, StateGraph

    HAS_LANGGRAPH = True
except ModuleNotFoundError:
    END = "__end__"
    START = "__start__"
    StateGraph = None
    HAS_LANGGRAPH = False

from app.schemas import AssistantResponse, DocumentChunk, RelatedItem, SourceItem
from app.services.classifier import classify_query
from app.services.github_context import (
    fetch_recent_commits,
    fetch_recent_issues,
    fetch_recent_pull_requests,
    format_github_context,
)
from app.services.llm import synthesize_with_llm
from app.services.pipeline import build_pipeline_trace
from app.services.repository import get_repository_config, get_repository_index
from app.services.text_processing import split_sentences, tokenize


STOPWORDS = {
    "이",
    "그",
    "저",
    "은",
    "는",
    "이랑",
    "에서",
    "으로",
    "를",
    "을",
    "에",
    "의",
    "가",
    "도",
    "좀",
    "and",
    "the",
    "for",
    "with",
    "what",
    "how",
}

RUN_QUERY_KEYWORDS = {
    "실행",
    "실행방법",
    "실행법",
    "시작",
    "구동",
    "설치",
    "환경",
    "run",
    "start",
    "install",
    "setup",
    "serve",
    "dev",
}

RUN_SECTION_KEYWORDS = {
    "실행",
    "시작",
    "설치",
    "환경",
    "구동",
    "사용",
    "getting started",
    "quick start",
    "installation",
    "install",
    "setup",
    "run",
    "usage",
}
CODE_BLOCK_PATTERN = re.compile(r"```([a-zA-Z0-9_-]*)\n([\s\S]*?)```")
COMMAND_HINTS = (
    "npm install",
    "npm run",
    "yarn",
    "pnpm",
    "pip install",
    "python ",
    "uvicorn",
    "docker compose",
    "docker-compose",
    "cd ",
)


class RagState(TypedDict, total=False):
    question: str
    query_type: str
    retrieved_chunks: list[DocumentChunk]
    sources: list[SourceItem]
    related_files: list[str]
    related_prs: list[RelatedItem]
    related_issues: list[RelatedItem]
    related_commits: list[RelatedItem]
    github_context: str
    answer: str
    confidence: str


def classify_query_node(state: RagState) -> RagState:
    question = state["question"]
    return {"query_type": classify_query(question)}


def retrieve_documents_node(state: RagState) -> RagState:
    repository_index = get_repository_index()
    question = state["question"]
    query_type = state.get("query_type", "document_qa")

    if query_type == "indexed_sources":
        return {
            "retrieved_chunks": [],
            "sources": [],
            "related_files": repository_index.docs_paths,
            "confidence": "high",
        }

    matches = search_chunks(question, repository_index.chunks)
    sources = build_sources(matches)

    return {
        "retrieved_chunks": matches,
        "sources": sources,
        "related_files": [source.path for source in sources],
        "confidence": confidence_for(matches),
    }


def lookup_github_context_node(state: RagState) -> RagState:
    query_type = state.get("query_type", "document_qa")
    repository = get_repository_config()

    if query_type not in {"recent_changes", "onboarding", "code_location"}:
        return {
            "related_prs": [],
            "related_issues": [],
            "related_commits": [],
            "github_context": "",
        }

    pull_requests = fetch_recent_pull_requests(repository.repo_name)
    issues = fetch_recent_issues(repository.repo_name)
    commits = fetch_recent_commits(repository.repo_name, repository.branch)

    return {
        "related_prs": pull_requests,
        "related_issues": issues,
        "related_commits": commits,
        "github_context": format_github_context(pull_requests, issues, commits),
    }


def synthesize_answer_node(state: RagState) -> RagState:
    repository = get_repository_config()
    question = state["question"]
    query_type = state["query_type"]
    matches = state.get("retrieved_chunks", [])
    github_context = state.get("github_context", "")

    if matches or github_context:
        llm_answer = synthesize_with_llm(
            repository.repo_name,
            question,
            query_type,
            matches,
            github_context,
        )
        if llm_answer:
            return {"answer": llm_answer}

    if query_type == "recent_changes":
        answer = build_recent_changes_answer(repository.repo_name, matches)
    elif query_type == "code_location":
        answer = build_code_location_answer(repository.repo_name, matches)
    elif query_type == "repository_summary":
        answer = build_repository_summary(repository.repo_name, matches)
    elif query_type == "onboarding":
        answer = build_onboarding_answer(repository.repo_name, matches)
    elif query_type == "indexed_sources":
        answer = build_indexed_sources_answer(repository.repo_name)
    else:
        answer = build_document_answer(repository.repo_name, question, matches)

    return {"answer": answer}


def build_rag_graph():
    if not HAS_LANGGRAPH or StateGraph is None:
        return None

    builder = StateGraph(RagState)
    builder.add_node("classify_query", classify_query_node)
    builder.add_node("retrieve_documents", retrieve_documents_node)
    builder.add_node("lookup_github_context", lookup_github_context_node)
    builder.add_node("synthesize_answer", synthesize_answer_node)
    builder.add_edge(START, "classify_query")
    builder.add_edge("classify_query", "retrieve_documents")
    builder.add_edge("retrieve_documents", "lookup_github_context")
    builder.add_edge("lookup_github_context", "synthesize_answer")
    builder.add_edge("synthesize_answer", END)
    return builder.compile()


RAG_GRAPH = build_rag_graph()


def run_rag_graph(question: str) -> AssistantResponse:
    if RAG_GRAPH is not None:
        result = RAG_GRAPH.invoke({"question": question})
    else:
        result = run_sequential_rag(question)

    query_type = result.get("query_type", "document_qa")

    return AssistantResponse(
        answer=result.get("answer", ""),
        sources=result.get("sources", []),
        related_files=result.get("related_files", []),
        related_prs=result.get("related_prs", []),
        related_issues=result.get("related_issues", []),
        related_commits=result.get("related_commits", []),
        confidence=result.get("confidence", "low"),
        query_type=query_type,
        pipeline_trace=build_pipeline_trace(query_type),
    )


def run_sequential_rag(question: str) -> RagState:
    state: RagState = {"question": question}
    state.update(classify_query_node(state))
    state.update(retrieve_documents_node(state))
    state.update(lookup_github_context_node(state))
    state.update(synthesize_answer_node(state))
    return state


def search_chunks(question: str, chunks: list[DocumentChunk], top_k: int = 4) -> list[DocumentChunk]:
    query_tokens = meaningful_tokens(question)
    if not chunks:
        return []
    if not query_tokens:
        return []

    scored: list[tuple[float, DocumentChunk]] = []
    for chunk in chunks:
        score = score_chunk(question, query_tokens, chunk)
        if score < 2.5:
            continue
        scored.append((score, chunk))

    if not scored:
        return []

    scored.sort(key=lambda item: item[0], reverse=True)
    return [chunk for _, chunk in scored[:top_k]]


def score_chunk(question: str, query_tokens: list[str], chunk: DocumentChunk) -> float:
    section_title = chunk.section_title or ""
    chunk_text = f"{chunk.title}\n{chunk.path}\n{section_title}\n{chunk.content}".lower()
    chunk_tokens = tokenize(chunk_text)
    token_set = set(chunk_tokens)
    score = 0.0

    for token in query_tokens:
        if token in token_set:
            score += 3.0
        elif token in chunk_text:
            score += 1.5

    if chunk.path.lower().startswith("readme"):
        score += 1.5
    if chunk.path.lower().startswith("docs/"):
        score += 1.0

    joined_question = question.strip().lower()
    if joined_question and joined_question in chunk_text:
        score += 4.0

    score += best_sentence_score(query_tokens, chunk.content)
    score += intent_boost(question, chunk)
    return score


def intent_boost(question: str, chunk: DocumentChunk) -> float:
    normalized_question = question.lower()
    section_title = (chunk.section_title or "").lower()
    content = chunk.content.lower()
    score = 0.0

    is_run_question = any(keyword in normalized_question for keyword in RUN_QUERY_KEYWORDS)
    if is_run_question:
        if any(keyword in section_title for keyword in RUN_SECTION_KEYWORDS):
            score += 12.0
        if any(keyword in content for keyword in ["npm install", "npm run", "pip install", "python ", "uvicorn", "docker compose", "docker-compose"]):
            score += 8.0
        if chunk.path.lower() in {"package.json", "requirements.txt", "dockerfile", "docker-compose.yml", "docker-compose.yaml"}:
            score += 5.0

    return score


def best_sentence_score(query_tokens: list[str], content: str) -> float:
    best = 0.0
    for sentence in split_sentences(content)[:24]:
        lowered = sentence.lower()
        local = 0.0
        for token in query_tokens:
            if token in lowered:
                local += 0.8
        best = max(best, local)
    return best


def build_sources(chunks: list[DocumentChunk]) -> list[SourceItem]:
    seen: set[str] = set()
    sources: list[SourceItem] = []
    for chunk in chunks:
        if chunk.path in seen:
            continue
        seen.add(chunk.path)
        sources.append(SourceItem(title=chunk.title, path=chunk.path, source_type=chunk.source_type))
    return sources


def build_document_answer(repo_name: str, question: str, matches: list[DocumentChunk]) -> str:
    if not matches:
        return (
            f"## 답변\n\n"
            f"`{repo_name}` 문서에서 질문 `{question}`에 직접 대응하는 근거를 찾지 못했습니다.\n\n"
            f"## 상태\n\n"
            f"- 현재 인덱싱된 문서와 코드 조각만으로는 답을 단정할 수 없습니다.\n"
            f"- 다른 표현으로 다시 질문하거나 브랜치를 바꿔 확인해 보세요."
        )

    evidence = "\n\n".join(build_evidence_blocks(question, matches))
    return (
        f"## 답변\n\n"
        f"`{repo_name}`에서 질문 `{question}`와 직접 관련된 근거를 찾았습니다.\n\n"
        f"## 근거\n\n"
        f"{evidence}"
    )


def build_repository_summary(repo_name: str, matches: list[DocumentChunk]) -> str:
    if not matches:
        return (
            f"## 답변\n\n"
            f"`{repo_name}` 저장소 구조를 요약할 직접 근거를 찾지 못했습니다."
        )

    summary = "\n\n".join(build_evidence_blocks("구조 요약", matches))
    return f"## 답변\n\n`{repo_name}` 저장소 구조와 관련해 확인된 근거입니다.\n\n## 근거\n\n{summary}"


def build_onboarding_answer(repo_name: str, matches: list[DocumentChunk]) -> str:
    if not matches:
        return f"## 답변\n\n`{repo_name}` 온보딩 순서를 바로 안내할 만큼 직접적인 근거를 찾지 못했습니다."

    steps = "\n\n".join(build_evidence_blocks("온보딩", matches))
    return f"## 답변\n\n`{repo_name}` 온보딩에 활용할 수 있는 근거입니다.\n\n## 근거\n\n{steps}"


def build_recent_changes_answer(repo_name: str, matches: list[DocumentChunk]) -> str:
    if not matches:
        return (
            f"## 답변\n\n"
            f"`{repo_name}` 문서에서는 최근 변경사항에 대한 직접 근거를 찾지 못했습니다.\n\n"
            f"## 상태\n\n"
            f"- 이 질문은 문서보다 PR/이슈 조회가 더 적합합니다."
        )

    summary = "\n\n".join(build_evidence_blocks("최근 변경", matches))
    return f"## 답변\n\n`{repo_name}` 문서에서 최근 변경과 관련해 확인된 근거입니다.\n\n## 근거\n\n{summary}"


def build_code_location_answer(repo_name: str, matches: list[DocumentChunk]) -> str:
    if not matches:
        return (
            f"## 답변\n\n"
            f"`{repo_name}`에서 코드 위치를 특정할 직접 근거를 찾지 못했습니다.\n\n"
            f"## 상태\n\n"
            f"- 현재는 문서와 일부 실행 관련 코드 조각만 인덱싱되어 있습니다."
        )

    summary = "\n\n".join(build_evidence_blocks("코드 위치", matches))
    return f"## 답변\n\n`{repo_name}`에서 코드 위치와 관련해 확인된 근거입니다.\n\n## 근거\n\n{summary}"


def build_indexed_sources_answer(repo_name: str) -> str:
    repository_index = get_repository_index()
    if not repository_index.chunks:
        return (
            f"## 답변\n\n"
            f"`{repo_name}`에서 아직 인덱싱된 문서나 코드가 없습니다.\n\n"
            f"## 다음 단계\n\n"
            f"- 레포 URL과 브랜치를 선택한 뒤 `레포 연결`을 먼저 실행해 주세요."
        )

    grouped: dict[str, str] = {}
    for chunk in repository_index.chunks:
        grouped[chunk.path] = chunk.source_type

    documents = [path for path, source_type in grouped.items() if source_type == "document"]
    code_files = [path for path, source_type in grouped.items() if source_type == "code"]

    document_lines = "\n".join(f"- `{path}`" for path in sorted(documents)) or "- 없음"
    code_lines = "\n".join(f"- `{path}`" for path in sorted(code_files)) or "- 없음"

    return (
        f"## 답변\n\n"
        f"`{repo_name}`에서 현재 확인할 수 있는 인덱싱 대상은 아래와 같습니다.\n\n"
        f"## 문서\n\n"
        f"{document_lines}\n\n"
        f"## 코드/설정\n\n"
        f"{code_lines}\n\n"
        f"## 참고\n\n"
        f"- 현재 응답은 위 파일들에서 검색된 근거를 기반으로 생성됩니다.\n"
        f"- 목록에 없는 파일은 아직 답변 근거로 사용하지 않습니다."
    )


def build_evidence_blocks(question: str, matches: list[DocumentChunk]) -> list[str]:
    lines: list[str] = []
    for chunk in matches:
        excerpt = best_excerpt(question, chunk)
        heading = f"{chunk.path}"
        if chunk.section_title:
            heading = f"{heading} > {chunk.section_title}"
        lines.append(
            "\n".join(
                [
                    f"### `{heading}`",
                    f"_source_type_: `{chunk.source_type}`",
                    "",
                    excerpt if excerpt.startswith("```") else f"> {excerpt}",
                ]
            )
        )
    return lines


def best_excerpt(question: str, chunk: DocumentChunk, max_length: int = 220) -> str:
    if any(keyword in question.lower() for keyword in RUN_QUERY_KEYWORDS):
        command_snippet = best_command_snippet(chunk.content)
        if command_snippet:
            return command_snippet

    excerpt = best_matching_sentence(question, chunk)
    excerpt = excerpt.replace("\n", " ").strip()
    return excerpt[:max_length].rstrip()


def best_command_snippet(content: str) -> str:
    for match in CODE_BLOCK_PATTERN.finditer(content):
        language = match.group(1) or "bash"
        body = match.group(2).strip()
        lowered = body.lower()
        if any(hint in lowered for hint in COMMAND_HINTS):
            return f"```{language}\n{body}\n```"

    command_lines = []
    for raw_line in content.splitlines():
        line = raw_line.strip()
        lowered = line.lower()
        if any(hint in lowered for hint in COMMAND_HINTS):
            command_lines.append(line)

    if command_lines:
        return "```bash\n" + "\n".join(command_lines[:8]) + "\n```"

    return ""


def best_matching_sentence(question: str, chunk: DocumentChunk) -> str:
    sentences = split_sentences(chunk.content)
    if not sentences:
        return chunk.content.strip()

    best_sentence = sentences[0]
    best_score = -1.0
    query_tokens = meaningful_tokens(question)
    context_tokens = meaningful_tokens(f"{chunk.title} {chunk.path}")
    run_question = any(keyword in question.lower() for keyword in RUN_QUERY_KEYWORDS)

    for sentence in sentences[:20]:
        lowered = sentence.lower()
        score = 0.0
        for token in query_tokens:
            if token in lowered:
                score += 2.0
        for token in context_tokens:
            if token in lowered:
                score += 0.5
        if run_question and any(keyword in lowered for keyword in ["npm ", "pip ", "python ", "uvicorn", "docker", "실행", "설치"]):
            score += 6.0
        if score > best_score:
            best_score = score
            best_sentence = sentence

    return best_sentence


def meaningful_tokens(text: str) -> list[str]:
    tokens = []
    for token in tokenize(text):
        if len(token) <= 1:
            continue
        if token in STOPWORDS:
            continue
        tokens.append(token)
    return tokens


def confidence_for(matches: list[DocumentChunk]) -> str:
    if len(matches) >= 3:
        return "high"
    if matches:
        return "medium"
    return "low"

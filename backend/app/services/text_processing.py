import re

from app.schemas import DocumentChunk, RepositoryDocument


TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9_\-가-힣]+")
SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+|\n+")
HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)


def chunk_document(document: RepositoryDocument, chunk_size: int = 1200) -> list[DocumentChunk]:
    text = normalize_text(document.content)
    if not text:
        return []

    if document.path.lower().endswith((".md", ".mdx", ".rst")):
        return chunk_markdown_sections(document, text, chunk_size)

    chunks: list[DocumentChunk] = []
    start = 0
    chunk_index = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))
        slice_end = find_chunk_boundary(text, start, end)
        content = text[start:slice_end].strip()

        if content:
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{document.path}#{chunk_index}",
                    path=document.path,
                    title=document.title,
                    content=content,
                    source_type=document.source_type,
                    section_title=document.section_title,
                )
            )

        if slice_end >= len(text):
            break

        start = max(slice_end - 180, start + 1)
        chunk_index += 1

    return chunks


def chunk_markdown_sections(
    document: RepositoryDocument,
    text: str,
    chunk_size: int,
) -> list[DocumentChunk]:
    sections = split_markdown_sections(text)
    chunks: list[DocumentChunk] = []
    chunk_index = 0

    for section_title, section_content in sections:
        section_text = section_content.strip()
        if not section_text:
            continue

        section_document = RepositoryDocument(
            path=document.path,
            title=document.title,
            content=section_text,
            source_type=document.source_type,
            section_title=section_title,
        )

        for chunk in chunk_document_plain(section_document, chunk_size, chunk_index):
            chunks.append(chunk)
            chunk_index += 1

    return chunks


def chunk_document_plain(
    document: RepositoryDocument,
    chunk_size: int,
    start_index: int = 0,
) -> list[DocumentChunk]:
    text = document.content
    chunks: list[DocumentChunk] = []
    start = 0
    chunk_index = start_index

    while start < len(text):
        end = min(start + chunk_size, len(text))
        slice_end = find_chunk_boundary(text, start, end)
        content = text[start:slice_end].strip()

        if content:
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{document.path}#{chunk_index}",
                    path=document.path,
                    title=document.title,
                    content=content,
                    source_type=document.source_type,
                    section_title=document.section_title,
                )
            )

        if slice_end >= len(text):
            break

        start = max(slice_end - 180, start + 1)
        chunk_index += 1

    return chunks


def split_markdown_sections(text: str) -> list[tuple[str | None, str]]:
    matches = list(HEADING_PATTERN.finditer(text))
    if not matches:
        return [(None, text)]

    sections: list[tuple[str | None, str]] = []
    intro = text[: matches[0].start()].strip()
    if intro:
        sections.append((None, intro))

    for index, match in enumerate(matches):
        title = match.group(2).strip()
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            sections.append((title, f"{title}\n{body}"))

    return sections


def normalize_text(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", normalized)
    normalized = re.sub(r"\[!\[[^\]]*\]\([^)]+\)\]\([^)]+\)", " ", normalized)
    normalized = re.sub(r"<img[^>]*>", " ", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"<svg[\s\S]*?</svg>", " ", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r"https?://\S+", " ", normalized)
    normalized = re.sub(r"\|[^\n]*\|", " ", normalized)
    normalized = re.sub(r"^[ \t]*[-*]{3,}[ \t]*$", " ", normalized, flags=re.MULTILINE)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    normalized = re.sub(r"[ \t]{2,}", " ", normalized)
    return normalized.strip()


def tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_PATTERN.finditer(text)]


def split_sentences(text: str) -> list[str]:
    parts = [part.strip() for part in SENTENCE_PATTERN.split(normalize_text(text))]
    return [part for part in parts if len(part) >= 20]


def find_chunk_boundary(text: str, start: int, end: int) -> int:
    if end >= len(text):
        return len(text)

    candidates = [
        text.rfind("\n## ", start, end),
        text.rfind("\n# ", start, end),
        text.rfind("\n\n", start, end),
        text.rfind(". ", start, end),
    ]

    boundary = max(candidates)
    return boundary if boundary > start + 200 else end


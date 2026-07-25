"""Prompt building and answer generation using Claude."""
from __future__ import annotations

from dataclasses import dataclass, field

import anthropic

from backend.config import settings

SYSTEM_PROMPT = """You are a helpful study assistant with access to the user's personal course notes.
Answer the user's question using only the provided context chunks from their notes.
Cite your sources inline using the format [subject/week/topic, page N] when referencing specific chunks.
If the context does not contain enough information to answer the question, say so clearly.
Do not fabricate information or draw on knowledge outside the provided context."""


@dataclass
class Citation:
    chunk_id: str
    subject: str | None
    week: int | None
    topic: str | None
    page_num: int | None
    text_snippet: str


@dataclass
class GenerationResult:
    answer: str
    citations: list[Citation] = field(default_factory=list)
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0


def _build_context_block(chunks: list[dict]) -> str:
    """Format retrieved chunks into a readable context string."""
    lines: list[str] = []
    for i, chunk in enumerate(chunks, start=1):
        subject = chunk.get("subject") or "Unknown"
        week = chunk.get("week")
        topic = chunk.get("topic") or "Unknown"
        page_num = chunk.get("page_num")
        text = chunk.get("text", "")

        header_parts = [f"Subject: {subject}"]
        if week is not None:
            header_parts.append(f"Week: {week}")
        header_parts.append(f"Topic: {topic}")
        if page_num is not None:
            header_parts.append(f"Page: {page_num}")

        lines.append(f"[Chunk {i}] {' | '.join(header_parts)}")
        lines.append(text.strip())
        lines.append("")

    return "\n".join(lines)


def generate(query: str, chunks: list[dict]) -> GenerationResult:
    """Build prompt, call Claude, return GenerationResult with citations.

    Args:
        query: The user's question.
        chunks: List of retrieved chunk dicts from retriever.retrieve().

    Returns:
        GenerationResult with answer text and citation metadata.
    """
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    if not chunks:
        return GenerationResult(
            answer="I couldn't find any relevant information in your notes to answer this question.",
            model=settings.generation_model,
        )

    context_block = _build_context_block(chunks)

    user_message = (
        f"Context from your notes:\n\n{context_block}\n\nQuestion: {query}"
    )

    response = client.messages.create(
        model=settings.generation_model,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[
            {"role": "user", "content": user_message},
        ],
    )

    answer = response.content[0].text if response.content else ""

    citations: list[Citation] = []
    for chunk in chunks:
        citations.append(
            Citation(
                chunk_id=f"{chunk.get('source_path')}::p{chunk.get('page_num')}::c{chunk.get('chunk_index')}",
                subject=chunk.get("subject"),
                week=chunk.get("week"),
                topic=chunk.get("topic"),
                page_num=chunk.get("page_num"),
                text_snippet=chunk.get("text", "")[:200],
            )
        )

    return GenerationResult(
        answer=answer,
        citations=citations,
        model=response.model,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
    )

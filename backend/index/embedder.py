"""Chunking and embedding logic for the indexing pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field

import openai
import tiktoken
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from backend.config import settings


@dataclass
class Chunk:
    text: str
    chunk_index: int
    chunk_id: str  # f"{source_path}::p{page_num}::c{chunk_index}"
    metadata: dict = field(default_factory=dict)


def _get_encoder() -> tiktoken.Encoding:
    return tiktoken.get_encoding("cl100k_base")


def chunk_page(text: str, metadata: dict) -> list[Chunk]:
    """Split a page's text into Chunk objects based on token count."""
    encoder = _get_encoder()
    tokens = encoder.encode(text)
    source_path = metadata.get("source_path", "unknown")
    page_num = metadata.get("page_num", 0)

    if len(tokens) <= settings.chunk_token_limit:
        chunk_id = f"{source_path}::p{page_num}::c0"
        return [
            Chunk(
                text=text,
                chunk_index=0,
                chunk_id=chunk_id,
                metadata={**metadata, "chunk_index": 0},
            )
        ]

    # Sub-chunk with overlap
    chunk_size = settings.chunk_size
    overlap = settings.chunk_overlap
    chunks: list[Chunk] = []
    start = 0
    chunk_index = 0

    while start < len(tokens):
        end = min(start + chunk_size, len(tokens))
        chunk_tokens = tokens[start:end]
        chunk_text = encoder.decode(chunk_tokens)
        chunk_id = f"{source_path}::p{page_num}::c{chunk_index}"
        chunks.append(
            Chunk(
                text=chunk_text,
                chunk_index=chunk_index,
                chunk_id=chunk_id,
                metadata={**metadata, "chunk_index": chunk_index},
            )
        )
        if end == len(tokens):
            break
        start += chunk_size - overlap
        chunk_index += 1

    return chunks


@retry(
    retry=retry_if_exception_type(openai.RateLimitError),
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=1, max=60),
    reraise=True,
)
def _embed_batch(client: openai.OpenAI, texts: list[str]) -> list[list[float]]:
    response = client.embeddings.create(
        input=texts,
        model=settings.embedding_model,
    )
    # Sort by index to ensure correct order
    sorted_data = sorted(response.data, key=lambda e: e.index)
    return [e.embedding for e in sorted_data]


def embed_chunks(chunks: list[Chunk]) -> list[list[float]]:
    """Embed all chunks using OpenAI, returning a list of embedding vectors."""
    client = openai.OpenAI(api_key=settings.openai_api_key)
    texts = [c.text for c in chunks]
    embeddings: list[list[float]] = []

    for i in range(0, len(texts), settings.embed_batch_size):
        batch = texts[i : i + settings.embed_batch_size]
        batch_embeddings = _embed_batch(client, batch)
        embeddings.extend(batch_embeddings)

    return embeddings

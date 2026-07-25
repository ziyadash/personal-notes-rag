"""Query embedding and ChromaDB retrieval."""
from __future__ import annotations

import openai

from backend.config import settings
from backend.index.vectorstore import query as chroma_query


def embed_query(query: str) -> list[float]:
    """Embed a query string using OpenAI text-embedding-3-small."""
    client = openai.OpenAI(api_key=settings.openai_api_key)
    response = client.embeddings.create(
        input=[query],
        model=settings.embedding_model,
    )
    return response.data[0].embedding


def retrieve(
    query: str,
    subject_filter: str | None = None,
    top_k: int | None = None,
) -> list[dict]:
    """Embed query, search ChromaDB, return list of chunk dicts.

    Each dict has keys:
        text, subject, week, topic, doc_type, page_num,
        source_path, chunk_index, distance
    """
    k = top_k if top_k is not None else settings.retrieval_top_k
    query_embedding = embed_query(query)

    where: dict | None = None
    if subject_filter:
        where = {"subject": subject_filter}

    # vectorstore.query already returns list[dict] with keys: text, metadata, distance
    raw_results = chroma_query(
        embedding=query_embedding,
        n_results=k,
        where=where,
    )

    chunks: list[dict] = []
    for item in raw_results:
        meta = item.get("metadata") or {}
        chunks.append(
            {
                "text": item.get("text", ""),
                "subject": meta.get("subject"),
                "week": meta.get("week"),
                "topic": meta.get("topic"),
                "doc_type": meta.get("doc_type"),
                "page_num": meta.get("page_num"),
                "source_path": meta.get("source_path"),
                "chunk_index": meta.get("chunk_index"),
                "distance": item.get("distance"),
            }
        )

    return chunks

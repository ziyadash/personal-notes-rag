"""ChromaDB wrapper for the Notes RAG vector store."""

from __future__ import annotations

import chromadb
from chromadb.api.models.Collection import Collection

from backend.config import settings
from backend.index.embedder import Chunk


def get_collection() -> Collection:
    """Get or create the ChromaDB collection."""
    client = chromadb.PersistentClient(path=str(settings.chroma_path))
    return client.get_or_create_collection(name=settings.chroma_collection)


def add_chunks(chunks: list[Chunk], embeddings: list[list[float]]) -> int:
    """Add chunks to the collection, skipping any IDs that already exist.

    Returns the number of chunks actually added.
    """
    if not chunks:
        return 0

    collection = get_collection()
    ids = [c.chunk_id for c in chunks]

    # Check which IDs already exist
    existing = collection.get(ids=ids, include=[])
    existing_ids: set[str] = set(existing["ids"])

    new_chunks = [c for c in chunks if c.chunk_id not in existing_ids]
    new_embeddings = [emb for c, emb in zip(chunks, embeddings) if c.chunk_id not in existing_ids]

    if not new_chunks:
        return 0

    collection.add(
        documents=[c.text for c in new_chunks],
        embeddings=new_embeddings,
        metadatas=[c.metadata for c in new_chunks],
        ids=[c.chunk_id for c in new_chunks],
    )
    return len(new_chunks)


def query(
    embedding: list[float],
    n_results: int = 5,
    where: dict | None = None,
) -> list[dict]:
    """Search the collection and return results as list of {text, metadata, distance}."""
    collection = get_collection()
    kwargs: dict = {
        "query_embeddings": [embedding],
        "n_results": n_results,
        "include": ["documents", "metadatas", "distances"],
    }
    if where:
        kwargs["where"] = where

    results = collection.query(**kwargs)

    output: list[dict] = []
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    for doc, meta, dist in zip(docs, metas, distances):
        output.append({"text": doc, "metadata": meta, "distance": dist})

    return output


def get_all_subjects() -> list[str]:
    """Return a sorted list of distinct subject values from collection metadata."""
    collection = get_collection()
    # Fetch all metadata; ChromaDB doesn't support distinct queries natively
    results = collection.get(include=["metadatas"])
    subjects: set[str] = set()
    for meta in results.get("metadatas", []):
        if meta and "subject" in meta:
            subjects.add(str(meta["subject"]))
    return sorted(subjects)

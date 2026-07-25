"""CLI entry point for the indexing pipeline.

Usage:
    python -m backend.index.run
"""

from __future__ import annotations

import sys

from tqdm import tqdm

from backend.ingest.db import get_unindexed_pages, mark_indexed, init_db
from backend.index.embedder import chunk_page, embed_chunks, Chunk
from backend.index import vectorstore


def main() -> None:
    init_db()

    pages = get_unindexed_pages()
    if not pages:
        print("No unindexed pages found.")
        return

    print(f"Found {len(pages)} unindexed page(s). Chunking...")

    # Collect all chunks and track which page each chunk belongs to
    all_chunks: list[Chunk] = []
    page_chunk_counts: list[tuple[object, int]] = []  # (page, number of chunks)

    for page in tqdm(pages, desc="Chunking pages"):
        metadata = {
            "subject": page.subject,
            "week": page.week,
            "topic": page.topic,
            "doc_type": page.doc_type,
            "page_num": page.page_num,
            "source_path": page.source_path,
        }
        chunks = chunk_page(page.content or "", metadata)
        page_chunk_counts.append((page, len(chunks)))
        all_chunks.extend(chunks)

    total_chunks = len(all_chunks)
    print(f"Created {total_chunks} chunk(s). Embedding...")

    if not all_chunks:
        print("No chunks to embed.")
        return

    try:
        embeddings = embed_chunks(all_chunks)
    except Exception as exc:
        print(f"Embedding failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print("Adding to ChromaDB...")
    added = vectorstore.add_chunks(all_chunks, embeddings)

    print("Marking pages as indexed...")
    chunk_cursor = 0
    for page, count in tqdm(page_chunk_counts, desc="Marking indexed"):
        mark_indexed([page.id])
        chunk_cursor += count

    print(
        f"\nDone. {len(pages)} page(s) indexed, "
        f"{total_chunks} chunk(s) created, {added} chunk(s) added to vector store."
    )


if __name__ == "__main__":
    main()

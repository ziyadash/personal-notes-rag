"""CLI entry point: python -m backend.ingest.run --notes-dir ./notes"""
from __future__ import annotations

import argparse
from pathlib import Path

from tqdm import tqdm

from backend.config import settings
from backend.ingest.db import init_db, insert_page, page_exists
from backend.ingest.extractor import extract_pages
from backend.ingest.ocr import ocr_image
from backend.ingest.walker import walk_notes


def run(notes_dir: Path, dry_run: bool = False) -> None:
    init_db()
    records = walk_notes(notes_dir)

    if not records:
        print("No PDFs found.")
        return

    total_pages = 0
    ocr_pages = 0
    skipped = 0

    for rec in tqdm(records, desc="PDFs"):
        pages = extract_pages(rec.pdf_path)
        for page in pages:
            if page_exists(rec.source_path, page.page_num):
                skipped += 1
                continue

            if dry_run:
                action = "text" if page.has_text_layer else "OCR"
                print(f"  [{action}] {rec.source_path} p{page.page_num}")
                total_pages += 1
                continue

            if page.has_text_layer:
                content = page.text or ""
                ocr_model = None
            else:
                content = ocr_image(page.image_b64 or "")
                ocr_model = settings.ocr_model
                ocr_pages += 1

            insert_page(
                source_path=rec.source_path,
                subject=rec.subject,
                week=rec.week,
                topic=rec.topic,
                doc_type=rec.doc_type,
                page_num=page.page_num,
                total_pages=page.total_pages,
                text_layer=page.has_text_layer,
                ocr_model=ocr_model,
                content=content,
            )
            total_pages += 1

    if dry_run:
        print(f"\nDry run: would process {total_pages} pages across {len(records)} PDFs.")
    else:
        print(f"\nDone: {total_pages} pages ingested ({ocr_pages} via OCR, {skipped} skipped as already present).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest PDF notes into SQLite.")
    parser.add_argument("--notes-dir", type=Path, default=settings.notes_dir)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    run(args.notes_dir, dry_run=args.dry_run)

"""CLI entry point for ingestion.

Modes:
  --source dir       Walk a notes/ directory (original behaviour, good for testing)
  --source manifest  Walk the Samsung Notes export via manifest.json (production)

Examples:
  python -m backend.ingest.run --source dir --notes-dir ./notes --dry-run
  python -m backend.ingest.run --source manifest --manifest-root ~/dev/extract_samsung_notes/output
"""
from __future__ import annotations

import argparse
from pathlib import Path

from tqdm import tqdm

from backend.config import settings
from backend.ingest.db import (
    delete_pages_for_source,
    init_db,
    insert_page,
    page_exists,
)
from backend.ingest.extractor import extract_pages
from backend.ingest.ocr import ocr_image


def _ingest_records(records: list, dry_run: bool) -> None:
    total_pages = 0
    ocr_pages = 0
    skipped_pdfs = 0
    reingested_pdfs = 0

    for rec in tqdm(records, desc="PDFs"):
        manifest_at = getattr(rec, "manifest_at", None)

        # Check if already ingested with the same manifest_at timestamp
        if page_exists(rec.source_path, manifest_at):
            skipped_pdfs += 1
            continue

        # manifest_at changed (re-export) or first time — delete stale rows
        pages = extract_pages(rec.pdf_path)

        if dry_run:
            for page in pages:
                action = "text" if not page.needs_ocr else (
                    "OCR+merge" if page.text_layer_content else "OCR"
                )
                print(f"  [{action}] {rec.source_path} p{page.page_num}")
            total_pages += len(pages)
            continue

        # Remove stale rows before re-inserting
        deleted = delete_pages_for_source(rec.source_path)
        if deleted:
            reingested_pdfs += 1

        title = getattr(rec, "title", None)
        note_date = getattr(rec, "note_date", None)
        folder_path = getattr(rec, "folder_path", None)
        subject = rec.subject
        week = rec.week
        topic = getattr(rec, "topic", None)
        doc_type = getattr(rec, "doc_type", None)

        for page in pages:
            if page.needs_ocr:
                content = ocr_image(page.image_b64 or "", page.text_layer_content)
                ocr_model = settings.ocr_model
                ocr_pages += 1
            else:
                content = page.text or ""
                ocr_model = None

            insert_page(
                source_path=rec.source_path,
                subject=subject,
                week=week,
                topic=topic,
                doc_type=doc_type,
                page_num=page.page_num,
                total_pages=page.total_pages,
                text_layer=page.has_text_layer,
                ocr_model=ocr_model,
                content=content,
                title=title,
                note_date=note_date,
                folder_path=folder_path,
                manifest_at=manifest_at,
            )
            total_pages += 1

    if dry_run:
        print(f"\nDry run: would process {total_pages} pages across {len(records) - skipped_pdfs} PDFs "
              f"({skipped_pdfs} already up-to-date).")
    else:
        print(f"\nDone: {total_pages} pages ingested ({ocr_pages} via OCR). "
              f"{skipped_pdfs} PDFs up-to-date, {reingested_pdfs} re-ingested due to re-export.")


def run_dir(notes_dir: Path, dry_run: bool = False) -> None:
    from backend.ingest.walker import walk_notes
    init_db()
    records = walk_notes(notes_dir)
    if not records:
        print("No PDFs found.")
        return
    _ingest_records(records, dry_run)


def run_manifest(manifest_root: Path, extract_project: Path | None = None, dry_run: bool = False) -> None:
    from backend.ingest.manifest_walker import walk_manifest
    init_db()
    records = walk_manifest(manifest_root, extract_project)
    if not records:
        print("No records found in manifest.")
        return
    print(f"Found {len(records)} PDFs across all courses.")
    _ingest_records(records, dry_run)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest PDF notes into SQLite.")
    parser.add_argument(
        "--source",
        choices=["dir", "manifest"],
        default="dir",
        help="'dir' walks a notes/ directory; 'manifest' uses the Samsung Notes export manifest.",
    )
    parser.add_argument("--notes-dir", type=Path, default=settings.notes_dir,
                        help="Notes directory (--source dir only).")
    parser.add_argument(
        "--manifest-root", type=Path,
        default=Path.home() / "dev/extract_samsung_notes/output",
        help="Path to the Samsung Notes export output/ directory (--source manifest only).",
    )
    parser.add_argument(
        "--extract-project", type=Path, default=None,
        help="Path to extract_samsung_notes repo (default: ~/dev/extract_samsung_notes).",
    )
    parser.add_argument("--dry-run", action="store_true",
                        help="Print what would be processed without calling the OCR API.")
    args = parser.parse_args()

    if args.source == "manifest":
        run_manifest(args.manifest_root, args.extract_project, dry_run=args.dry_run)
    else:
        run_dir(args.notes_dir, dry_run=args.dry_run)

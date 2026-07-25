"""Walk the notes directory and produce structured PDFRecord metadata."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from backend.config import settings

_WEEK_RE = re.compile(r"Week\s+(\d+)\s*-\s*(.+)", re.IGNORECASE)


@dataclass
class PDFRecord:
    pdf_path: Path
    subject: str
    week: int | None
    topic: str | None
    doc_type: str
    source_path: str  # relative path from notes_dir


def walk_notes(notes_dir: Path | None = None) -> list[PDFRecord]:
    """Return a list of PDFRecords for every PDF found under notes_dir."""
    root = notes_dir or settings.notes_dir

    if not root.exists():
        print(f"Warning: notes_dir '{root}' does not exist. Nothing to ingest.")
        return []

    records: list[PDFRecord] = []

    for pdf_path in sorted(root.rglob("*.pdf")):
        rel = pdf_path.relative_to(root)
        parts = rel.parts  # e.g. ("ELEC3117", "Week 1 - Intro", "lecture.pdf")

        subject: str = parts[0] if len(parts) >= 1 else "unknown"

        week: int | None = None
        topic: str | None = None

        if len(parts) >= 3:
            folder_name = parts[1]
            m = _WEEK_RE.match(folder_name)
            if m:
                week = int(m.group(1))
                topic = m.group(2).strip()
            else:
                topic = folder_name

        doc_type: str = pdf_path.stem.lower()

        records.append(
            PDFRecord(
                pdf_path=pdf_path,
                subject=subject,
                week=week,
                topic=topic,
                doc_type=doc_type,
                source_path=str(rel),
            )
        )

    return records

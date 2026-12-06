"""Walk the Samsung Notes export using manifest.json for real titles and dates.

Uses pdf_match.py from the extract_samsung_notes project to map notes to their
PDF filenames, handling Samsung's filename mangling correctly.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

_WEEK_RE = re.compile(r"Week\s+(\d+)", re.IGNORECASE)

# Subject to skip entirely (personal project, not a course)
_SKIP_SUBJECTS = {"Theremin"}


@dataclass
class ManifestRecord:
    pdf_path: Path
    source_path: str      # relative to output root, e.g. "ELEC3106/Labs/lab1.pdf"
    subject: str          # top-level folder = course code
    folder_path: str      # full folder relative path, e.g. "ELEC3106/Labs"
    title: str            # real note title from manifest
    note_date: str        # last-modified date string from manifest
    week: int | None      # parsed from any path segment
    manifest_at: str      # folder's export timestamp (for re-ingest detection)


def _parse_week(parts: tuple[str, ...]) -> int | None:
    for part in parts:
        m = _WEEK_RE.search(part)
        if m:
            return int(m.group(1))
    return None


def walk_manifest(output_root: Path, extract_project_path: Path | None = None) -> list[ManifestRecord]:
    """Return one ManifestRecord per exported PDF, using manifest.json for metadata."""
    manifest_path = output_root / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"manifest.json not found at {manifest_path}")

    # Add extract_samsung_notes to path so we can import pdf_match
    extract_root = extract_project_path or Path.home() / "dev/extract_samsung_notes"
    if str(extract_root) not in sys.path:
        sys.path.insert(0, str(extract_root))

    from pdf_match import match_pdfs  # type: ignore[import]

    manifest: dict[str, dict] = json.loads(manifest_path.read_text())
    records: list[ManifestRecord] = []

    for folder_path, entry in manifest.items():
        if entry.get("status") != "done":
            continue

        subject = folder_path.split("/")[0]
        if subject in _SKIP_SUBJECTS:
            continue

        path_parts = tuple(folder_path.split("/"))
        week = _parse_week(path_parts)
        manifest_at: str = entry.get("at", "")

        notes: list[list[str]] = entry.get("notes", [])
        files: list[str] = entry.get("files", [])

        matched: dict[tuple[str, str], str] = match_pdfs(notes, files)
        matched_filenames = set(matched.values())

        # Primary: matched notes with real title + date
        for (title, note_date), filename in matched.items():
            pdf_path = output_root / folder_path / filename
            if not pdf_path.exists():
                continue
            records.append(ManifestRecord(
                pdf_path=pdf_path,
                source_path=f"{folder_path}/{filename}",
                subject=subject,
                folder_path=folder_path,
                title=title,
                note_date=note_date,
                week=week,
                manifest_at=manifest_at,
            ))

        # Fallback: any files not matched (e.g. duplicate-title edge case)
        for filename in files:
            if filename in matched_filenames:
                continue
            pdf_path = output_root / folder_path / filename
            if not pdf_path.exists():
                continue
            records.append(ManifestRecord(
                pdf_path=pdf_path,
                source_path=f"{folder_path}/{filename}",
                subject=subject,
                folder_path=folder_path,
                title=filename.replace(".pdf", ""),  # best we can do
                note_date="",
                week=week,
                manifest_at=manifest_at,
            ))

    return sorted(records, key=lambda r: r.source_path)

"""SQLite read/write for ingested pages."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from backend.config import settings


@dataclass
class PageRecord:
    id: int
    source_path: str
    subject: str | None
    week: int | None
    topic: str | None
    doc_type: str | None
    page_num: int
    total_pages: int | None
    text_layer: bool
    ocr_model: str | None
    content: str | None
    indexed: bool
    # New fields (may be absent in older rows — default to None)
    title: str | None = field(default=None)
    note_date: str | None = field(default=None)
    folder_path: str | None = field(default=None)
    manifest_at: str | None = field(default=None)


def _conn() -> sqlite3.Connection:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(settings.db_path))
    con.row_factory = sqlite3.Row
    return con


def init_db() -> None:
    with _conn() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS pages (
              id           INTEGER PRIMARY KEY AUTOINCREMENT,
              source_path  TEXT NOT NULL,
              subject      TEXT,
              week         INTEGER,
              topic        TEXT,
              doc_type     TEXT,
              page_num     INTEGER NOT NULL,
              total_pages  INTEGER,
              text_layer   BOOLEAN NOT NULL DEFAULT FALSE,
              ocr_model    TEXT,
              content      TEXT,
              indexed      BOOLEAN NOT NULL DEFAULT FALSE,
              title        TEXT,
              note_date    TEXT,
              folder_path  TEXT,
              manifest_at  TEXT,
              created_at   DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_pages_indexed    ON pages(indexed);
            CREATE INDEX IF NOT EXISTS idx_pages_subject    ON pages(subject);
            CREATE INDEX IF NOT EXISTS idx_pages_manifest   ON pages(source_path, manifest_at);
        """)
        # Migrate existing DBs that predate the new columns
        existing = {row[1] for row in con.execute("PRAGMA table_info(pages)").fetchall()}
        for col, definition in [
            ("title",       "TEXT"),
            ("note_date",   "TEXT"),
            ("folder_path", "TEXT"),
            ("manifest_at", "TEXT"),
        ]:
            if col not in existing:
                con.execute(f"ALTER TABLE pages ADD COLUMN {col} {definition}")


def page_exists(source_path: str, manifest_at: str | None = None) -> bool:
    """Return True if this source_path is already ingested with the same manifest_at."""
    with _conn() as con:
        if manifest_at:
            row = con.execute(
                "SELECT id FROM pages WHERE source_path=? AND manifest_at=? LIMIT 1",
                (source_path, manifest_at),
            ).fetchone()
        else:
            # Legacy dir-based ingestion: key on path + any page
            row = con.execute(
                "SELECT id FROM pages WHERE source_path=? LIMIT 1",
                (source_path,),
            ).fetchone()
        return row is not None


def delete_pages_for_source(source_path: str) -> int:
    """Delete all pages for a source that is being re-ingested. Returns rows deleted."""
    with _conn() as con:
        cur = con.execute("DELETE FROM pages WHERE source_path=?", (source_path,))
        return cur.rowcount


def insert_page(
    source_path: str,
    subject: str | None,
    week: int | None,
    topic: str | None,
    doc_type: str | None,
    page_num: int,
    total_pages: int,
    text_layer: bool,
    ocr_model: str | None,
    content: str,
    title: str | None = None,
    note_date: str | None = None,
    folder_path: str | None = None,
    manifest_at: str | None = None,
) -> int:
    with _conn() as con:
        cur = con.execute(
            """INSERT INTO pages
               (source_path, subject, week, topic, doc_type, page_num, total_pages,
                text_layer, ocr_model, content, title, note_date, folder_path, manifest_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (source_path, subject, week, topic, doc_type, page_num, total_pages,
             text_layer, ocr_model, content, title, note_date, folder_path, manifest_at),
        )
        return cur.lastrowid  # type: ignore[return-value]


def get_unindexed_pages() -> list[PageRecord]:
    with _conn() as con:
        rows = con.execute(
            "SELECT * FROM pages WHERE indexed=FALSE AND content IS NOT NULL"
        ).fetchall()
        return [_row_to_record(r) for r in rows]


def mark_indexed(page_ids: list[int]) -> None:
    if not page_ids:
        return
    placeholders = ",".join("?" * len(page_ids))
    with _conn() as con:
        con.execute(
            f"UPDATE pages SET indexed=TRUE WHERE id IN ({placeholders})",
            page_ids,
        )


def get_subjects() -> list[str]:
    with _conn() as con:
        rows = con.execute(
            "SELECT DISTINCT subject FROM pages WHERE subject IS NOT NULL ORDER BY subject"
        ).fetchall()
        return [r["subject"] for r in rows]


def _row_to_record(r: sqlite3.Row) -> PageRecord:
    d = dict(r)
    return PageRecord(
        id=d["id"],
        source_path=d["source_path"],
        subject=d.get("subject"),
        week=d.get("week"),
        topic=d.get("topic"),
        doc_type=d.get("doc_type"),
        page_num=d["page_num"],
        total_pages=d.get("total_pages"),
        text_layer=bool(d["text_layer"]),
        ocr_model=d.get("ocr_model"),
        content=d.get("content"),
        indexed=bool(d["indexed"]),
        title=d.get("title"),
        note_date=d.get("note_date"),
        folder_path=d.get("folder_path"),
        manifest_at=d.get("manifest_at"),
    )

"""SQLite read/write for ingested pages."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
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


def _conn() -> sqlite3.Connection:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(settings.db_path))
    con.row_factory = sqlite3.Row
    return con


def init_db() -> None:
    with _conn() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS pages (
              id          INTEGER PRIMARY KEY AUTOINCREMENT,
              source_path TEXT NOT NULL,
              subject     TEXT,
              week        INTEGER,
              topic       TEXT,
              doc_type    TEXT,
              page_num    INTEGER NOT NULL,
              total_pages INTEGER,
              text_layer  BOOLEAN NOT NULL DEFAULT FALSE,
              ocr_model   TEXT,
              content     TEXT,
              indexed     BOOLEAN NOT NULL DEFAULT FALSE,
              created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_pages_indexed ON pages(indexed);
            CREATE INDEX IF NOT EXISTS idx_pages_subject ON pages(subject);
        """)


def page_exists(source_path: str, page_num: int) -> bool:
    with _conn() as con:
        row = con.execute(
            "SELECT id FROM pages WHERE source_path=? AND page_num=?",
            (source_path, page_num),
        ).fetchone()
        return row is not None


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
) -> int:
    with _conn() as con:
        cur = con.execute(
            """INSERT INTO pages
               (source_path, subject, week, topic, doc_type, page_num, total_pages,
                text_layer, ocr_model, content)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (source_path, subject, week, topic, doc_type, page_num, total_pages,
             text_layer, ocr_model, content),
        )
        return cur.lastrowid  # type: ignore[return-value]


def get_unindexed_pages() -> list[PageRecord]:
    with _conn() as con:
        rows = con.execute(
            "SELECT * FROM pages WHERE indexed=FALSE AND content IS NOT NULL"
        ).fetchall()
        return [PageRecord(**dict(r)) for r in rows]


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

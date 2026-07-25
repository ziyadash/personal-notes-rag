"""Integration tests for the Notes RAG pipeline.

Runs the full ingest → index pipeline end-to-end using a real PDF
but with monkeypatched OCR and embedding calls so no API keys are needed.

Run with:
    pytest tests/test_integration.py -v
"""
from __future__ import annotations

import os
import sqlite3
import tempfile
from pathlib import Path

import pytest

# Provide dummy env vars so pydantic-settings doesn't raise on import
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ant-dummy")
os.environ.setdefault("OPENAI_API_KEY", "sk-dummy")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _create_test_pdf(path: Path) -> None:
    """Create a small PDF with text content using reportlab."""
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path))
    c.setFont("Helvetica", 12)
    c.drawString(72, 750, "ELEC3117 — Week 1: Introduction to Electrical Engineering")
    c.drawString(72, 730, "")
    c.drawString(72, 710, "Ohm's Law states that V = IR where:")
    c.drawString(72, 690, "  V = voltage (Volts)")
    c.drawString(72, 670, "  I = current (Amperes)")
    c.drawString(72, 650, "  R = resistance (Ohms)")
    c.drawString(72, 630, "")
    c.drawString(72, 610, "Kirchhoff's Voltage Law (KVL): The sum of voltages around")
    c.drawString(72, 590, "any closed loop in a circuit equals zero.")
    c.drawString(72, 570, "Kirchhoff's Current Law (KCL): The sum of currents entering")
    c.drawString(72, 550, "a node equals the sum of currents leaving the node.")
    c.save()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def tmp_env(tmp_path, monkeypatch):
    """Set up isolated DB and chroma paths so tests don't touch real data."""
    db_path = tmp_path / "notes.db"
    chroma_path = tmp_path / "chroma"
    notes_dir = tmp_path / "notes"
    notes_dir.mkdir()

    monkeypatch.setenv("DB_PATH", str(db_path))
    monkeypatch.setenv("CHROMA_PATH", str(chroma_path))
    monkeypatch.setenv("NOTES_DIR", str(notes_dir))

    # Re-import settings with the new env vars
    # We patch the module-level settings object directly
    import backend.config as cfg_module
    import backend.ingest.db as db_module
    import backend.index.vectorstore as vs_module

    monkeypatch.setattr(cfg_module.settings, "db_path", db_path)
    monkeypatch.setattr(cfg_module.settings, "chroma_path", chroma_path)
    monkeypatch.setattr(cfg_module.settings, "notes_dir", notes_dir)

    # db_module and vs_module use settings at call time, so patching settings is sufficient
    return {
        "tmp_path": tmp_path,
        "db_path": db_path,
        "chroma_path": chroma_path,
        "notes_dir": notes_dir,
    }


@pytest.fixture()
def sample_pdf(tmp_env):
    """Create a real PDF under notes/ELEC3117/Week 1 - Intro/lecture.pdf."""
    notes_dir: Path = tmp_env["notes_dir"]
    week_dir = notes_dir / "ELEC3117" / "Week 1 - Intro"
    week_dir.mkdir(parents=True)
    pdf_path = week_dir / "lecture.pdf"
    _create_test_pdf(pdf_path)
    return pdf_path


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_ingest_stores_page_in_sqlite(tmp_env, sample_pdf, monkeypatch):
    """Full ingest pipeline writes a page record to SQLite."""
    # Monkeypatch OCR so it doesn't need a real API key
    import backend.ingest.ocr as ocr_module
    monkeypatch.setattr(ocr_module, "ocr_image", lambda img_b64: "mocked transcription")

    import backend.ingest.run as ingest_run
    ingest_run.run(notes_dir=tmp_env["notes_dir"])

    db_path: Path = tmp_env["db_path"]
    assert db_path.exists(), "SQLite database was not created"

    con = sqlite3.connect(str(db_path))
    rows = con.execute("SELECT * FROM pages").fetchall()
    con.close()

    assert len(rows) >= 1, "Expected at least one page record in SQLite"
    # Verify the source_path is set
    con = sqlite3.connect(str(db_path))
    row = con.execute("SELECT source_path, subject, week, topic FROM pages LIMIT 1").fetchone()
    con.close()

    assert "ELEC3117" in row[0]
    assert row[1] == "ELEC3117"
    assert row[2] == 1
    assert "Intro" in (row[3] or "")


def test_index_marks_pages_as_indexed(tmp_env, sample_pdf, monkeypatch):
    """Full index pipeline marks pages as indexed in SQLite."""
    # Monkeypatch OCR
    import backend.ingest.ocr as ocr_module
    monkeypatch.setattr(ocr_module, "ocr_image", lambda img_b64: "mocked transcription")

    # Monkeypatch embedding so it returns fake vectors
    import backend.index.embedder as embedder_module
    monkeypatch.setattr(
        embedder_module,
        "embed_chunks",
        lambda chunks: [[0.1] * 1536 for _ in chunks],
    )

    # Run ingest first
    import backend.ingest.run as ingest_run
    ingest_run.run(notes_dir=tmp_env["notes_dir"])

    # Verify pages exist and are unindexed
    import backend.ingest.db as db_module
    unindexed = db_module.get_unindexed_pages()
    assert len(unindexed) >= 1, "Expected unindexed pages after ingest"

    # Run index pipeline
    import backend.index.run as index_run
    index_run.main()

    # All pages should now be indexed
    still_unindexed = db_module.get_unindexed_pages()
    assert len(still_unindexed) == 0, (
        f"Expected 0 unindexed pages after indexing, got {len(still_unindexed)}"
    )


def test_walker_finds_pdf(tmp_env, sample_pdf):
    """Walker correctly finds and parses the PDF path into metadata."""
    from backend.ingest.walker import walk_notes

    records = walk_notes(tmp_env["notes_dir"])
    assert len(records) == 1
    rec = records[0]
    assert rec.subject == "ELEC3117"
    assert rec.week == 1
    assert rec.topic == "Intro"
    assert rec.doc_type == "lecture"


def test_extractor_finds_text_layer(sample_pdf):
    """Extractor finds the text layer in our reportlab PDF."""
    from backend.ingest.extractor import extract_pages

    pages = extract_pages(sample_pdf)
    assert len(pages) == 1
    page = pages[0]
    assert page.has_text_layer is True
    assert page.text is not None
    assert len(page.text) > 50


def test_chunker_produces_chunks():
    """chunk_page splits text into Chunk objects correctly."""
    from backend.index.embedder import chunk_page

    text = "This is a test sentence about electrical engineering. " * 20
    metadata = {"source_path": "test/path.pdf", "page_num": 1}
    chunks = chunk_page(text, metadata)
    assert len(chunks) >= 1
    for chunk in chunks:
        assert chunk.text
        assert chunk.chunk_id.startswith("test/path.pdf::p1::")


def test_subjects_from_db(tmp_env, sample_pdf, monkeypatch):
    """get_subjects() returns subjects stored during ingest."""
    import backend.ingest.ocr as ocr_module
    monkeypatch.setattr(ocr_module, "ocr_image", lambda img_b64: "mocked transcription")

    import backend.ingest.run as ingest_run
    ingest_run.run(notes_dir=tmp_env["notes_dir"])

    import backend.ingest.db as db_module
    subjects = db_module.get_subjects()
    assert "ELEC3117" in subjects

"""Ingestion API routes."""
from __future__ import annotations

import threading
import traceback
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from backend.config import settings
from backend.ingest.db import (
    init_db,
    get_subjects,
    insert_page,
    page_exists,
    get_unindexed_pages,
    mark_indexed,
)
from backend.ingest.walker import walk_notes
from backend.ingest.extractor import extract_pages
from backend.ingest.ocr import ocr_image
from backend.index.embedder import chunk_page, embed_chunks
from backend.index.vectorstore import add_chunks as chroma_add_chunks

router = APIRouter()

# In-memory job store: job_id -> job state dict
_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()


class IngestRequest(BaseModel):
    subject_filter: str | None = None


class JobStatus(BaseModel):
    job_id: str
    status: Literal["pending", "running", "completed", "failed"]
    started_at: str
    finished_at: str | None = None
    total_pdfs: int = 0
    processed_pdfs: int = 0
    total_chunks: int = 0
    error: str | None = None


class SubjectsResponse(BaseModel):
    subjects: list[str]


def _run_ingestion(job_id: str, subject_filter: str | None) -> None:
    """Background thread: walk, extract, embed, and index all PDFs."""
    def _update(key: str, value) -> None:
        with _jobs_lock:
            _jobs[job_id][key] = value

    try:
        _update("status", "running")

        init_db()
        records = walk_notes(settings.notes_dir)

        if subject_filter:
            records = [r for r in records if r.subject == subject_filter]

        _update("total_pdfs", len(records))

        total_chunks = 0

        for i, record in enumerate(records):
            # Extract PageData objects from the PDF
            pages = extract_pages(record.pdf_path)

            page_ids: list[int] = []

            for page_data in pages:
                # Skip pages already in the DB
                if page_exists(record.source_path, page_data.page_num):
                    continue

                if page_data.has_text_layer:
                    content = page_data.text or ""
                    ocr_model = None
                else:
                    content = ocr_image(page_data.image_b64 or "")
                    ocr_model = settings.ocr_model

                page_id = insert_page(
                    source_path=record.source_path,
                    subject=record.subject,
                    week=record.week,
                    topic=record.topic,
                    doc_type=record.doc_type,
                    page_num=page_data.page_num,
                    total_pages=page_data.total_pages,
                    text_layer=page_data.has_text_layer,
                    ocr_model=ocr_model,
                    content=content,
                )
                page_ids.append(page_id)

            # Now chunk, embed, and index all newly inserted pages
            unindexed = get_unindexed_pages()
            # Filter to only pages belonging to this record
            record_pages = [p for p in unindexed if p.source_path == record.source_path]

            all_chunks_for_record = []
            for page_rec in record_pages:
                metadata = {
                    "source_path": page_rec.source_path,
                    "subject": page_rec.subject,
                    "week": page_rec.week,
                    "topic": page_rec.topic,
                    "doc_type": page_rec.doc_type,
                    "page_num": page_rec.page_num,
                }
                chunks = chunk_page(page_rec.content or "", metadata)
                all_chunks_for_record.extend(chunks)

            if all_chunks_for_record:
                embeddings = embed_chunks(all_chunks_for_record)
                chroma_add_chunks(all_chunks_for_record, embeddings)
                total_chunks += len(all_chunks_for_record)

            # Mark all pages for this record as indexed
            ids_to_mark = [p.id for p in record_pages]
            if ids_to_mark:
                mark_indexed(ids_to_mark)

            _update("processed_pdfs", i + 1)
            _update("total_chunks", total_chunks)

        with _jobs_lock:
            _jobs[job_id]["status"] = "completed"
            _jobs[job_id]["finished_at"] = datetime.utcnow().isoformat()

    except Exception:
        with _jobs_lock:
            _jobs[job_id]["status"] = "failed"
            _jobs[job_id]["error"] = traceback.format_exc()
            _jobs[job_id]["finished_at"] = datetime.utcnow().isoformat()


@router.post("/ingest", response_model=JobStatus, status_code=202)
async def start_ingest(request: IngestRequest) -> JobStatus:
    """Kick off an ingestion job in a background thread."""
    job_id = str(uuid.uuid4())
    started_at = datetime.utcnow().isoformat()

    job: dict = {
        "job_id": job_id,
        "status": "pending",
        "started_at": started_at,
        "finished_at": None,
        "total_pdfs": 0,
        "processed_pdfs": 0,
        "total_chunks": 0,
        "error": None,
    }

    with _jobs_lock:
        _jobs[job_id] = job

    thread = threading.Thread(
        target=_run_ingestion,
        args=(job_id, request.subject_filter),
        daemon=True,
    )
    thread.start()

    with _jobs_lock:
        snapshot = dict(_jobs[job_id])

    return JobStatus(**snapshot)


@router.get("/ingest/status/{job_id}", response_model=JobStatus)
async def get_ingest_status(job_id: str) -> JobStatus:
    """Return current status of an ingestion job."""
    with _jobs_lock:
        job = _jobs.get(job_id)

    if job is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    return JobStatus(**job)


@router.get("/subjects", response_model=SubjectsResponse)
async def list_subjects() -> SubjectsResponse:
    """Return all distinct subjects found in the database."""
    subjects = get_subjects()
    return SubjectsResponse(subjects=subjects)

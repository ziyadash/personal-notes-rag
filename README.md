# Personal Notes RAG

A retrieval-augmented generation (RAG) system that ingests your PDF lecture notes, indexes them in a local vector store, and lets you ask questions answered directly from your own notes. It uses Claude (Anthropic) for OCR of handwritten pages and for answer generation, and OpenAI embeddings + ChromaDB for semantic search.

---

## Prerequisites

- **Python 3.11+**
- **Node.js 18+** (for the frontend)
- An **Anthropic API key** (for OCR + answer generation)
- An **OpenAI API key** (for embeddings)

---

## Setup

### 1. Python environment

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Environment variables

```bash
cp .env.example .env
# Edit .env and add your keys:
#   ANTHROPIC_API_KEY=sk-ant-...
#   OPENAI_API_KEY=sk-...
```

### 3. Add your notes

Place PDFs under `notes/` following this structure:

```
notes/
  SUBJECT_CODE/
    Week N - Topic Name/
      lecture.pdf
      tutorial.pdf
      ...
```

Example:

```
notes/
  ELEC3117/
    Week 1 - Intro/
      lecture.pdf
    Week 2 - Circuit Analysis/
      lecture.pdf
```

A sample dummy PDF is provided at `notes/ELEC3117/Week 1 - Intro/lecture.pdf`. You can regenerate it with:

```bash
python scripts/create_dummy_notes.py
```

### 4. Ingest PDFs

```bash
python -m backend.ingest.run --notes-dir ./notes
```

This walks the notes directory, extracts text layers (or OCRs handwritten pages via Claude vision), and stores every page in SQLite.

### 5. Index (embed + vectorize)

```bash
python -m backend.index.run
```

Chunks all unindexed pages, embeds them via OpenAI, and upserts into ChromaDB.

### 6. Start the API server

```bash
uvicorn backend.api.main:app --reload --port 8000
```

### 7. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

### 8. Open the app

Navigate to **http://localhost:5173** in your browser.

---

## CLI Reference

### Ingest

```
python -m backend.ingest.run [OPTIONS]

Options:
  --notes-dir PATH    Root directory of PDF notes (default: ./notes)
  --dry-run           Print what would be ingested without writing to DB
```

### Index

```
python -m backend.index.run

Reads all unindexed pages from SQLite, chunks them, embeds them,
and adds them to ChromaDB. Marks pages as indexed when done.
```

---

## Architecture

```
notes/
  SUBJECT/Week N - Topic/file.pdf
         |
         v
  ┌──────────────┐
  │  walker.py   │  Walks directory tree, parses subject/week/topic from path
  └──────┬───────┘
         |
         v
  ┌──────────────┐
  │ extractor.py │  Opens PDF with PyMuPDF; extracts text layer per page
  └──────┬───────┘
         |
    text layer?
     yes  |  no
          |   \
          |  ┌──────────┐
          |  │  ocr.py  │  Rasterises page → sends PNG to Claude vision
          |  └────┬─────┘
          \       /
           v     v
  ┌──────────────┐
  │    db.py     │  Writes page content + metadata to SQLite
  └──────┬───────┘
         |
         v
  ┌──────────────┐
  │ embedder.py  │  Chunks text by token count; calls OpenAI embeddings API
  └──────┬───────┘
         |
         v
  ┌──────────────┐
  │vectorstore.py│  Upserts chunks + embeddings into ChromaDB
  └──────┬───────┘
         |
         v
  ┌─────────────────────────────────────────┐
  │          FastAPI (api/main.py)          │
  │  POST /api/ingest   — trigger pipeline  │
  │  GET  /api/subjects — list subjects     │
  │  POST /api/query    — ask a question    │
  └──────┬──────────────────────────────────┘
         |
    POST /api/query
         |
         v
  ┌──────────────┐
  │ retriever.py │  Embeds query → ChromaDB similarity search
  └──────┬───────┘
         |
         v
  ┌──────────────┐
  │ generator.py │  Builds prompt with retrieved chunks → Claude → answer
  └──────────────┘
         |
         v
    JSON response: { answer, citations, model, tokens }
```

---

## Running Tests

```bash
# Smoke tests only (no API keys needed)
pytest tests/test_smoke.py -v

# Full integration tests (no API keys needed — OCR and embeddings are mocked)
pytest tests/test_integration.py -v
```

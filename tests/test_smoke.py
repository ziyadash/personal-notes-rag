"""Smoke tests: verify all modules import without error.

These tests do NOT require API keys or a running database.
They will fail if there are syntax errors or unresolvable imports.
"""
from __future__ import annotations

import os
import sys

# Provide dummy env vars so pydantic-settings doesn't raise on import
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ant-dummy")
os.environ.setdefault("OPENAI_API_KEY", "sk-dummy")


def test_import_config():
    import backend.config  # noqa: F401


def test_import_walker():
    import backend.ingest.walker  # noqa: F401


def test_import_extractor():
    import backend.ingest.extractor  # noqa: F401


def test_import_ocr():
    import backend.ingest.ocr  # noqa: F401


def test_import_db():
    import backend.ingest.db  # noqa: F401


def test_import_ingest_run():
    import backend.ingest.run  # noqa: F401


def test_import_embedder():
    import backend.index.embedder  # noqa: F401


def test_import_vectorstore():
    import backend.index.vectorstore  # noqa: F401


def test_import_index_run():
    import backend.index.run  # noqa: F401


def test_import_retriever():
    import backend.query.retriever  # noqa: F401


def test_import_generator():
    import backend.query.generator  # noqa: F401


def test_import_api_main():
    import backend.api.main  # noqa: F401


def test_import_routes_ingest():
    import backend.api.routes.ingest  # noqa: F401


def test_import_routes_query():
    import backend.api.routes.query  # noqa: F401


def test_import_manifest_walker():
    import backend.ingest.manifest_walker  # noqa: F401

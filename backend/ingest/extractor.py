"""Extract text or rasterised images from PDF pages using pymupdf."""
from __future__ import annotations

import base64
from dataclasses import dataclass

import fitz  # pymupdf

from backend.config import settings


@dataclass
class PageData:
    page_num: int        # 1-based
    total_pages: int
    text: str | None     # set if text layer is usable
    image_b64: str | None  # set if OCR is needed (PNG base64)
    has_text_layer: bool


def extract_pages(pdf_path: str | object) -> list[PageData]:
    """Return a PageData for every page in the PDF."""
    doc = fitz.open(str(pdf_path))
    total = len(doc)
    results: list[PageData] = []

    for i, page in enumerate(doc):
        raw_text = page.get_text("text").strip()
        if len(raw_text) >= settings.text_layer_min_chars:
            results.append(PageData(
                page_num=i + 1,
                total_pages=total,
                text=raw_text,
                image_b64=None,
                has_text_layer=True,
            ))
        else:
            mat = fitz.Matrix(settings.raster_dpi / 72, settings.raster_dpi / 72)
            pix = page.get_pixmap(matrix=mat)
            png_bytes = pix.tobytes("png")
            results.append(PageData(
                page_num=i + 1,
                total_pages=total,
                text=None,
                image_b64=base64.b64encode(png_bytes).decode(),
                has_text_layer=False,
            ))

    doc.close()
    return results

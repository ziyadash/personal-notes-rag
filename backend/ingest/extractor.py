"""Extract text or rasterised images from PDF pages using pymupdf."""
from __future__ import annotations

import base64
from dataclasses import dataclass

import fitz  # pymupdf

from backend.config import settings


@dataclass
class PageData:
    page_num: int           # 1-based
    total_pages: int
    text: str | None        # text layer content (if usable and no images present)
    image_b64: str | None   # rasterised PNG (set when OCR is needed)
    has_text_layer: bool
    needs_ocr: bool         # True when page should be sent to vision model
    text_layer_content: str | None  # preserved text layer for slide+annotation pages


def _page_has_images(page: fitz.Page) -> bool:
    return len(page.get_images(full=False)) > 0


def extract_pages(pdf_path: str | object) -> list[PageData]:
    """Return a PageData for every page in the PDF.

    OCR is triggered when:
    - No usable text layer (pure handwriting), OR
    - Page has embedded images AND a text layer (slides with annotations on top —
      the text layer only contains printed slide text, not the user's handwriting).
    """
    doc = fitz.open(str(pdf_path))
    total = len(doc)
    results: list[PageData] = []

    for i, page in enumerate(doc):
        raw_text = page.get_text("text").strip()
        has_text = len(raw_text) >= settings.text_layer_min_chars
        has_images = _page_has_images(page)

        # Decide whether OCR is needed
        if not has_text:
            # Pure handwriting or blank — OCR required
            needs_ocr = True
        elif has_images:
            # Slide/doc with handwriting drawn on top — OCR to capture annotations
            needs_ocr = True
        else:
            # Plain text layer, no images — safe to use as-is
            needs_ocr = False

        if needs_ocr:
            mat = fitz.Matrix(settings.raster_dpi / 72, settings.raster_dpi / 72)
            pix = page.get_pixmap(matrix=mat)
            png_bytes = pix.tobytes("png")
            results.append(PageData(
                page_num=i + 1,
                total_pages=total,
                text=None,
                image_b64=base64.b64encode(png_bytes).decode(),
                has_text_layer=has_text,
                needs_ocr=True,
                text_layer_content=raw_text if has_text else None,
            ))
        else:
            results.append(PageData(
                page_num=i + 1,
                total_pages=total,
                text=raw_text,
                image_b64=None,
                has_text_layer=True,
                needs_ocr=False,
                text_layer_content=None,
            ))

    doc.close()
    return results

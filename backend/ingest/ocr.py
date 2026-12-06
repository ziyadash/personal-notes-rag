"""Vision model OCR for handwritten and annotated pages."""
from __future__ import annotations

import anthropic

from backend.config import settings

_SYSTEM = (
    "You are transcribing a university student's lecture notes from a Samsung tablet. "
    "The page may be pure handwriting, a slide or document with handwritten annotations on top, "
    "or a screenshot of lecture slides mixed with handwriting. "
    "Output only the transcribed text in clean markdown. "
    "Preserve headings, bullet points, numbered lists, and equations using LaTeX inline notation ($...$). "
    "If the page contains diagrams or circuit schematics, describe them briefly in italics before "
    "transcribing any surrounding text. "
    "Do not add commentary, preamble, or closing remarks."
)

_SYSTEM_WITH_TEXT = (
    "You are transcribing a university student's handwritten annotations from a lecture slide page. "
    "The printed slide text is provided separately below the image. "
    "Transcribe ONLY the handwritten annotations, corrections, and additions the student wrote on top "
    "of the slides — do not repeat the printed text. "
    "Output in clean markdown with equations as LaTeX inline notation ($...$). "
    "If there are no handwritten annotations visible, output an empty string."
)

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    return _client


def ocr_image(image_b64: str, existing_text: str | None = None) -> str:
    """Send a base64-encoded PNG to Claude vision and return transcribed text.

    If existing_text is provided (slide pages with a text layer), the OCR prompt
    targets only the handwritten annotations, then merges them with the existing text.
    """
    client = _get_client()

    if existing_text:
        system = _SYSTEM_WITH_TEXT
        user_text = (
            f"Transcribe the handwritten annotations on this page.\n\n"
            f"Printed slide text already captured:\n{existing_text}"
        )
    else:
        system = _SYSTEM
        user_text = "Transcribe this note page."

    response = client.messages.create(
        model=settings.ocr_model,
        max_tokens=4096,
        system=system,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": image_b64,
                        },
                    },
                    {"type": "text", "text": user_text},
                ],
            }
        ],
    )

    annotations = response.content[0].text.strip()  # type: ignore[index]

    if existing_text and annotations:
        # Merge: printed text first, then handwritten additions
        return f"{existing_text}\n\n---\n**Handwritten annotations:**\n{annotations}"
    elif existing_text:
        return existing_text
    else:
        return annotations

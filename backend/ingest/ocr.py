"""Vision model OCR for handwritten pages."""
from __future__ import annotations

import anthropic

from backend.config import settings

_SYSTEM = (
    "You are transcribing a handwritten student lecture note. "
    "Output only the transcribed text in clean markdown. "
    "Preserve headings, bullet points, numbered lists, and equations "
    "using LaTeX inline notation. Do not add commentary or preamble."
)

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    return _client


def ocr_image(image_b64: str) -> str:
    """Send a base64-encoded PNG to Claude vision and return transcribed text."""
    client = _get_client()
    response = client.messages.create(
        model=settings.ocr_model,
        max_tokens=4096,
        system=_SYSTEM,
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
                    {"type": "text", "text": "Transcribe this handwritten note page."},
                ],
            }
        ],
    )
    return response.content[0].text  # type: ignore[index]

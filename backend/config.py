"""Central configuration — all env vars and constants live here."""
from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    anthropic_api_key: str
    openai_api_key: str

    notes_dir: Path = Path("./notes")
    db_path: Path = Path("./data/notes.db")
    chroma_path: Path = Path("./data/chroma")
    chroma_collection: str = "notes"

    ocr_model: str = "claude-sonnet-4-6"
    generation_model: str = "claude-sonnet-4-6"
    embedding_model: str = "text-embedding-3-small"

    text_layer_min_chars: int = 50
    raster_dpi: int = 150
    chunk_token_limit: int = 800
    chunk_size: int = 500
    chunk_overlap: int = 100
    embed_batch_size: int = 50
    retrieval_top_k: int = 5

    port: int = 8000

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()

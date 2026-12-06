from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="CORTEX_",
        extra="ignore",
    )

    database_dsn: str = "postgresql://postgres@127.0.0.1:5432/cortexmcp"
    database_readonly_dsn: str = "postgresql://postgres@127.0.0.1:5432/cortexmcp"
    tesseract_cmd: str = ""
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_vision_model: str = "qwen2.5vl:3b"
    ollama_text_model: str = "qwen2.5:1.5b"
    capture_debounce_seconds: float = 2.0
    capture_keypause_seconds: float = 1.5
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache
def get_settings() -> Settings:
    return Settings()

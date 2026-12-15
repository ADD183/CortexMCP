from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from cortex.privacy.exclusions import (
    DEFAULT_BLOCKED_APPS,
    DEFAULT_BLOCKED_DOMAIN_SUBSTRINGS,
    DEFAULT_BLOCKED_DOMAINS,
    DEFAULT_BLOCKED_TITLE_KEYWORDS,
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="CORTEX_",
        extra="ignore",
    )

    database_dsn: str = "postgresql://postgres@127.0.0.1:5432/cortexmcp"
    database_readonly_dsn: str = "postgresql://postgres@127.0.0.1:5432/cortexmcp"
    mcp_user_id: str | None = None
    tesseract_cmd: str = ""
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_vision_model: str = "qwen2.5vl:3b"
    ollama_text_model: str = "qwen2.5:1.5b"
    tier2_enabled: bool = False
    capture_interval_seconds: float = 2.0
    capture_keypause_seconds: float = 1.5
    blocked_apps: list[str] = list(DEFAULT_BLOCKED_APPS)
    blocked_domains: list[str] = list(DEFAULT_BLOCKED_DOMAINS)
    blocked_domain_substrings: list[str] = list(DEFAULT_BLOCKED_DOMAIN_SUBSTRINGS)
    blocked_title_keywords: list[str] = list(DEFAULT_BLOCKED_TITLE_KEYWORDS)
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    ocr_psm: int = 11
    ocr_preprocess_variant: str = "baseline"
    ocr_upscale_target_width: int = 1600
    ocr_upscale_factor: float | None = None
    ocr_content_crop: bool = False
    ocr_crop_top_fraction: float = 0.08
    ocr_crop_bottom_fraction: float = 0.08
    ocr_layout_preserving: bool = False
    ocr_sparse_character_threshold: int = 40
    ocr_sparse_text_density_threshold: float = 50.0
    ocr_mean_confidence_threshold: float = 0.50
    ocr_low_confidence_word_threshold: float = 40.0
    ocr_low_confidence_word_ratio_threshold: float = 0.35


@lru_cache
def get_settings() -> Settings:
    return Settings()

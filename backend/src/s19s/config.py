from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
    )

    litellm_base_url: str = "http://localhost:4000"
    litellm_api_key: str = "sk-1234"
    litellm_model: str = "gpt-4o-mini"
    similarity_threshold: float = 0.6
    top_k_candidates: int = 3
    bulk_import_delay_ms: int = 400
    port: int = 8000
    data_dir: str = "data"
    theme_merge_threshold: float = 0.78


@lru_cache
def get_settings() -> Settings:
    return Settings()


def get_data_dir() -> Path:
    settings = get_settings()
    data_dir = Path(settings.data_dir)
    if not data_dir.is_absolute():
        data_dir = BACKEND_DIR / data_dir
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


class RuntimeSettings:
    """Mutable runtime settings overridable via the settings API."""

    def __init__(self, settings: Settings) -> None:
        self.model = settings.litellm_model
        self.similarity_threshold = settings.similarity_threshold
        self.top_k_candidates = settings.top_k_candidates

    def to_dict(self) -> dict:
        return {
            "model": self.model,
            "similarity_threshold": self.similarity_threshold,
            "top_k_candidates": self.top_k_candidates,
        }

    def update(self, **kwargs) -> None:
        if "model" in kwargs and kwargs["model"] is not None:
            self.model = kwargs["model"]
        if "similarity_threshold" in kwargs and kwargs["similarity_threshold"] is not None:
            self.similarity_threshold = float(kwargs["similarity_threshold"])
        if "top_k_candidates" in kwargs and kwargs["top_k_candidates"] is not None:
            self.top_k_candidates = int(kwargs["top_k_candidates"])

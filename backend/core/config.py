from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Sahaya"
    app_env: str = "development"
    app_version: str = "0.1.0"
    log_level: str = "INFO"
    secret_key: str = "dev-only-change-me"
    encryption_key: str = ""

    database_url: str = f"sqlite+aiosqlite:///{(ROOT / 'data' / 'sahaya.db').as_posix()}"

    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    cookie_name: str = "sahaya_token"

    frontend_origin: str = "http://localhost:3000"
    rate_limit_chat: str = "20/minute"
    rate_limit_auth: str = "10/minute"

    llm_provider: str = "ollama"
    llm_model: str = "qwen3:8b"
    llm_fallback_model: str = "qwen3:4b"
    ollama_base_url: str = "http://127.0.0.1:11434"
    max_context_tokens: int = 4096

    language_provider: str = "auto"
    translation_model_en_indic: str = "ai4bharat/indictrans2-en-indic-dist-200M"
    translation_model_indic_en: str = "ai4bharat/indictrans2-indic-en-dist-200M"
    lid_model: str = "indiclid"
    default_language: str = "en"

    embedding_provider: str = "auto"
    embedding_model: str = "BAAI/bge-m3"
    vector_db: str = "faiss"
    faiss_index_path: str = str(ROOT / "data" / "faiss" / "index.bin")
    faiss_meta_path: str = str(ROOT / "data" / "faiss" / "meta.json")
    rag_top_k: int = 5

    risk_threshold: str = "high"
    safety_provider: str = "hybrid"

    who_gho_base_url: str = "https://ghoapi.azureedge.net/api"
    datagov_api_key: str = ""
    datagov_base_url: str = "https://api.data.gov.in"
    ingestion_user_agent: str = "SahayaBot/0.1 (open-source student project)"
    ingestion_rate_limit_seconds: float = 2.0
    ingestion_cache_dir: str = str(ROOT / "data" / "cache")

    config_dir: str = str(ROOT / "config")
    knowledge_dir: str = str(ROOT / "knowledge")
    crisis_resources_path: str = str(ROOT / "config" / "crisis_resources.yaml")
    sources_path: str = str(ROOT / "config" / "sources.yaml")
    safety_lexicon_path: str = str(ROOT / "config" / "safety_lexicon.yaml")
    languages_path: str = str(ROOT / "config" / "languages.yaml")

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    Path(settings.faiss_index_path).parent.mkdir(parents=True, exist_ok=True)
    Path(settings.ingestion_cache_dir).mkdir(parents=True, exist_ok=True)
    Path(ROOT / "data").mkdir(parents=True, exist_ok=True)
    return settings

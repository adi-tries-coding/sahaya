from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Sahaya"
    app_env: str = "development"
    app_version: str = "0.1.0"
    log_level: str = "INFO"
    secret_key: str = "change-me-to-a-long-random-string"
    encryption_key: str = ""

    frontend_origin: str = "http://localhost:3000"
    database_url: str = f"sqlite+aiosqlite:///{(BACKEND_DIR / 'data' / 'sahaya.db').as_posix()}"

    access_token_expire_minutes: int = 480
    refresh_token_expire_days: int = 7
    cookie_secure: bool = False

    llm_provider: str = "ollama"
    llm_model: str = "qwen3:4b"
    llm_fallback_model: str = "mistral:latest"
    ollama_base_url: str = "http://127.0.0.1:11434"
    max_context_tokens: int = 2048
    llm_temperature: float = 0.7
    llm_timeout_seconds: float = 90.0
    llm_keep_alive: str = "30m"
    llm_num_predict: int = 256
    llm_think: str = "off"
    rag_top_k: int = 3
    rag_min_score: float = 0.32
    debug_pipeline: bool = False
    log_raw_llm: bool = False

    embedding_provider: str = "hash"
    embedding_model: str = "BAAI/bge-m3"
    embedding_model_path: str = str(BACKEND_DIR / "data" / "emb" / "bge-m3")
    embedding_fallback_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    vector_db: str = "faiss"
    faiss_index_path: str = str(BACKEND_DIR / "data" / "faiss" / "index")

    translation_provider: str = "indictrans2"
    translation_indic_en: str = Field(
        default="ai4bharat/indictrans2-indic-en-dist-200M",
        validation_alias=AliasChoices(
            "translation_indic_en",
            "TRANSLATION_INDIC_EN",
            "TRANSLATION_MODEL_INDIC_EN",
        ),
    )
    translation_en_indic: str = Field(
        default="ai4bharat/indictrans2-en-indic-dist-200M",
        validation_alias=AliasChoices(
            "translation_en_indic",
            "TRANSLATION_EN_INDIC",
            "TRANSLATION_MODEL_EN_INDIC",
        ),
    )
    transliteration_provider: str = "indicxlit"
    transliteration_enabled: bool = True
    xlit_en_indic_path: str = str(BACKEND_DIR / "data" / "xlit" / "indicxlit_ct2_fp32")
    xlit_indic_en_path: str = str(BACKEND_DIR / "data" / "xlit" / "indicxlit_indic_en_ct2_fp32")
    load_indic_weights: bool = False
    generation_path: str = "direct"
    language_id_provider: str = "indiclid"
    load_asr_weights: bool = False
    asr_model_path: str = ""
    load_tts: bool = True
    tts_piper_dir: str = str(BACKEND_DIR / "data" / "tts")
    voicestudio_enabled: bool = True
    voicestudio_base_url: str = "http://127.0.0.1:3900"
    voicestudio_api_key: str = "local"
    voicestudio_voice: str = "demo0001"
    voicestudio_model: str = "omnivoice"
    voicestudio_timeout_seconds: float = 120.0

    risk_threshold: str = "high"
    crisis_resources_path: str = str(REPO_ROOT / "config" / "crisis_resources.yaml")
    safety_lexicon_path: str = str(REPO_ROOT / "config" / "safety_lexicon.yaml")
    sources_path: str = str(REPO_ROOT / "config" / "sources.yaml")
    languages_path: str = str(REPO_ROOT / "config" / "languages.yaml")
    kb_path: str = str(BACKEND_DIR / "data" / "kb")

    data_gov_api_key: str = ""
    datagov_api_key: str = ""
    who_gho_base_url: str = "https://ghoapi.azureedge.net/api"

    rate_limit_chat: str = "20/minute"
    rate_limit_auth: str = "10/minute"


@lru_cache
def get_settings() -> Settings:
    (BACKEND_DIR / "data").mkdir(parents=True, exist_ok=True)
    settings = Settings()
    if (
        settings.llm_provider == "ollama"
        and settings.llm_model
        and settings.llm_fallback_model
        and settings.llm_model == settings.llm_fallback_model
    ):
        import logging

        logging.getLogger("sahaya").warning(
            "LLM_MODEL and LLM_FALLBACK_MODEL are both %s. Set a different fallback tag.",
            settings.llm_model,
        )
    return settings

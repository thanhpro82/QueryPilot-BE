from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


def _url_origin(url: str) -> tuple[str, str] | None:
    parsed = urlsplit(url.strip())
    if not parsed.scheme or not parsed.netloc:
        return None
    return (parsed.scheme.lower(), parsed.netloc.lower())


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    supabase_url: str = ""
    supabase_anon_key: SecretStr = SecretStr("")
    supabase_service_role_key: SecretStr = SecretStr("")
    bigquery_project: str = "querypilot-data01"
    bigquery_dataset: str = "thelook_ecommerce_dw"
    google_application_credentials: str = ""
    llm_base_url: str = ""
    llm_model: str = ""
    llm_api_key: SecretStr = SecretStr("")
    allowed_origins: str = "http://localhost:3000,http://localhost:5173"
    # Embedding qua cổng FPT, dùng chung key LLM khi cùng địa chỉ. Đầu ra cố định 1536 chiều.
    embedding_base_url: str = "https://token-api.fpt.ai/v1"
    embedding_model: str = "Alibaba:Qwen3.7-Text-Embedding"
    embedding_api_key: SecretStr = SecretStr("")  # Để trống thì dùng chung llm_api_key
    rag_min_table_score: float = 0.30
    rag_min_example_score: float = 0.50

    def embedding_key(self) -> str:
        explicit = self.embedding_api_key.get_secret_value()
        if explicit:
            return explicit
        llm_origin = _url_origin(self.llm_base_url)
        embed_origin = _url_origin(self.embedding_base_url)
        if llm_origin and llm_origin == embed_origin:
            return self.llm_api_key.get_secret_value()
        return ""


@lru_cache
def settings() -> Settings:
    return Settings()

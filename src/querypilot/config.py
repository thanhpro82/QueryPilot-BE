from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_model: str = "text-embedding-3-small"
    embedding_api_key: SecretStr = SecretStr("")  # Để trống thì dùng chung llm_api_key
    rag_min_table_score: float = 0.30
    rag_min_example_score: float = 0.50

    def embedding_key(self) -> str:
        return (
            self.embedding_api_key.get_secret_value()
            or self.llm_api_key.get_secret_value()
        )


@lru_cache
def settings() -> Settings:
    return Settings()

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


@lru_cache
def settings() -> Settings:
    return Settings()

"""Configuração única do projeto: variáveis do ambiente ou do `.env`."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    google_maps_api_key: str | None = None
    mongodb_uri: str = ""
    mongodb_db: str = "zoning"


settings = Settings()

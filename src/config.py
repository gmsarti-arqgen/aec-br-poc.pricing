"""Configuração única do projeto: variáveis do ambiente ou do `.env`."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    google_maps_api_key: str = ""
    gmaps_cache_db: Path = Path("data/cache/gmaps_cache.db")
    locations_db: Path = Path("data/processed/locations.db")
    google_maps_api_key: str | None = None
    mongodb_uri: str = ""
    mongodb_db: str = "zoning"


settings = Settings()

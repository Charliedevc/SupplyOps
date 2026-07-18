from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SupplyOps"
    environment: str = "development"
    secret_key: str = "change-me-in-production-use-32-plus-characters"
    access_token_expire_minutes: int = 480
    database_url: str = "sqlite:///./supplyops.db"
    default_admin_username: str = "admin"
    default_admin_password: str = "admin123"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

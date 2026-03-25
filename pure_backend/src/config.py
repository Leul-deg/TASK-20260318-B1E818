from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    secret_key: str
    encryption_key: str
    access_token_expire_minutes: int
    refresh_token_expire_minutes: int = 10080
    store_name: str = "Pure Backend Store"
    store_address: str = "123 Demo Street"
    store_phone: str = "+1-000-000-0000"

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

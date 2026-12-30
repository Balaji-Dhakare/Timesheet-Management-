from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_host: str
    database_name: str
    database_port: int
    database_user: str
    database_password: str
    jwt_secret_key: str = Field(min_length=32)
    jwt_access_token_minutes: int = Field(default=30, gt=0)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
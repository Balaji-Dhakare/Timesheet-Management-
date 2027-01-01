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
    mail_username: str = ""
    mail_password: str = ""
    mail_from: str = "noreply@example.com"
    mail_port: int = Field(default=587, gt=0)
    mail_server: str = "localhost"
    mail_from_name: str = "Timesheet Management"
    mail_starttls: bool = True
    mail_ssl_tls: bool = False

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
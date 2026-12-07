import secrets
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./pulsetrace.db"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    access_token_minutes: int = 60
    frontend_origins: str = "http://localhost:5173"
    check_interval_seconds: int = 60
    seed_demo: bool = True
    openai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"

    @field_validator("jwt_secret")
    @classmethod
    def require_strong_jwt_secret(cls, value: str):
        if len(value) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters")
        return value

settings = Settings()

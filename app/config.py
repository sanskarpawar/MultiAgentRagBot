from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"

    jwt_secret: str = "change-me-in-production"
    jwt_expire_minutes: int = 60
    auth_username: str = "demo"
    auth_password: str = "demo"

    chroma_persist_dir: str = "./chroma_data"
    rag_top_k: int = 4
    rag_distance_threshold: float = 1.2

    openweather_api_key: str = ""
    weather_city: str = "London"

    mcp_todo_server_script: str = "mcp/todo_server.py"

    @property
    def chroma_path(self) -> Path:
        return Path(self.chroma_persist_dir).resolve()

    @property
    def mcp_todo_server_path(self) -> Path:
        root = Path(__file__).resolve().parent.parent
        return (root / self.mcp_todo_server_script).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()

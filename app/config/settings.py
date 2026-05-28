from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Azure API Management (primary)
    apim_subscription_key: str = ""
    apim_base_url: str = ""
    azure_openai_api_version: str = "2024-02-15-preview"
    azure_openai_embedding_api_version: str = "2024-02-15-preview"
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""

    # Direct OpenAI fallback (local dev / tests without APIM)
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"

    log_level: str = "INFO"

    jwt_secret: str = "change-me-in-production"
    jwt_expire_minutes: int = 60
    auth_username: str = "demo"
    auth_password: str = "demo"

    chroma_persist_dir: str = "./chroma_data"
    rag_top_k: int = 6
    # Max cosine distance to include in LLM context (higher = more permissive). Set 0 to send all top_k hits.
    rag_distance_threshold: float = 1.85

    openweather_api_key: str = ""
    weather_city: str = "London"

    mcp_todo_server_script: str = "mcp/todo_server.py"
    todo_store_path: str = "./data/todos.json"
    chat_sessions_path: str = "./data/chat_sessions.json"

    @property
    def use_apim(self) -> bool:
        return bool(self.apim_subscription_key and self.apim_base_url)

    @property
    def chroma_path(self) -> Path:
        return Path(self.chroma_persist_dir).resolve()

    @property
    def mcp_todo_server_path(self) -> Path:
        root = Path(__file__).resolve().parent.parent.parent
        return (root / self.mcp_todo_server_script).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()

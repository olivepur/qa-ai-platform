from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # OpenAI
    openai_api_key: str = ""
    openai_embedding_model: str = "text-embedding-3-small"
    openai_chat_model: str = "gpt-4o-mini"

    # PostgreSQL
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "aitest"
    postgres_password: str = "aitest_secret"
    postgres_db: str = "aitest_platform"

    # Qdrant
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333

    # Jira
    jira_base_url: str = ""
    jira_email: str = ""
    jira_api_token: str = ""
    jira_project_key: str = ""

    # Codebeamer
    codebeamer_base_url: str = ""
    codebeamer_username: str = ""
    codebeamer_password: str = ""
    codebeamer_project_id: str = ""

    # GitHub
    github_token: str = ""
    github_owner: str = ""
    github_repo: str = ""
    github_branch: str = "main"

    # App
    log_level: str = "INFO"
    environment: str = "development"
    chunk_size: int = 1000
    chunk_overlap: int = 200
    rag_top_k: int = 10

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def qdrant_url(self) -> str:
        return f"http://{self.qdrant_host}:{self.qdrant_port}"


@lru_cache
def get_settings() -> Settings:
    return Settings()

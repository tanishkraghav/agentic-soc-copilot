"""Runtime configuration for the agent service."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT_ENV = Path(__file__).resolve().parents[4] / ".env"


class Settings(BaseSettings):
    """Environment-backed service settings."""

    env: str = "development"
    log_level: str = "INFO"
    agent_confidence_threshold: float = 0.60
    incident_correlation_window_seconds: int = 300
    detection_api_url: str = "http://localhost:8001"
    agent_db_path: str = "soc_copilot.db"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    groq_api_key: str = ""
    llm_model: str = "openai/gpt-oss-120b"
    abuseipdb_api_key: str = ""

    model_config = SettingsConfigDict(
        env_file=(".env", str(_REPO_ROOT_ENV)),
        extra="ignore",
    )

    def parsed_cors_origins(self) -> list[str]:
        """Return configured CORS origins as a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()

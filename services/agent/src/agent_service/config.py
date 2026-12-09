"""Runtime configuration for the agent service."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-backed service settings."""

    env: str = "development"
    log_level: str = "INFO"
    agent_confidence_threshold: float = 0.60
    incident_correlation_window_seconds: int = 300
    detection_api_url: str = "http://localhost:8001"
    groq_api_key: str = ""
    llm_model: str = "llama-3.3-70b-versatile"
    abuseipdb_api_key: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

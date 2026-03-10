"""Centralised application settings via pydantic-settings."""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # OpenRouter
    openrouter_api_key: str = "sk-or-v1-changeme"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "arcee-ai/trinity-large-preview:free"

    # AgentFlow
    agentflow_api_key: str = "xxx-AAA-BBB-CCC"
    agentflow_endpoint: str = (
        "https://agentflow-backendprod.westeurope.prod.maersk.io"
        "/api/workflows/trigger/b9554f28-1fac-48c9-abb0-d18e128b1b09"
    )

    # Vector DB
    chroma_persist_dir: str = "./chroma_db"

    # App
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    log_level: str = "INFO"

    def cors_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",")]


settings = Settings()

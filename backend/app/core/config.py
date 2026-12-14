"""Application configuration settings for CogniStream."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    """Immutable application settings loaded from environment variables."""

    project_name: str = "CogniStream"
    project_description: str = "Developer Flow-State and Cognitive Load Analytics"
    version: str = "1.0.0"
    api_v1_prefix: str = "/api/v1"
    environment: str = os.getenv("COGNISTREAM_ENV", "development")
    debug: bool = os.getenv("COGNISTREAM_DEBUG", "false").lower() == "true"


settings = Settings()

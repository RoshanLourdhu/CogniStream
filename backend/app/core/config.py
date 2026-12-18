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
    simulator_base_url: str = os.getenv(
        "COGNISTREAM_SIMULATOR_URL",
        "http://localhost:8001",
    )
    simulator_timeout_seconds: float = float(
        os.getenv("COGNISTREAM_SIMULATOR_TIMEOUT", "5.0")
    )
    clickhouse_enabled: bool = (
        os.getenv("CLICKHOUSE_ENABLED", "false").lower() == "true"
    )
    clickhouse_host: str = os.getenv("CLICKHOUSE_HOST", "localhost")
    clickhouse_port: int = int(os.getenv("CLICKHOUSE_PORT", "8123"))
    clickhouse_database: str = os.getenv("CLICKHOUSE_DATABASE", "cognistream")
    clickhouse_table: str = os.getenv("CLICKHOUSE_TABLE", "activity_events")
    clickhouse_user: str = os.getenv("CLICKHOUSE_USER", "default")
    clickhouse_password: str = os.getenv("CLICKHOUSE_PASSWORD", "")


settings = Settings()

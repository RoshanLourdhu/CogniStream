"""Environment-backed configuration for CogniStream Apache Airflow DAGs."""

from dataclasses import dataclass
import os
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"


def ensure_backend_on_path() -> None:
    """Add the backend directory to sys.path so existing services can be reused."""
    backend_str = str(BACKEND_DIR)
    if backend_str not in sys.path:
        sys.path.insert(0, backend_str)


@dataclass(frozen=True)
class AirflowPipelineConfig:
    """Immutable configuration loaded from environment variables."""

    simulator_base_url: str = os.getenv(
        "SIMULATOR_BASE_URL",
        os.getenv("COGNISTREAM_SIMULATOR_URL", "http://localhost:8001"),
    )
    simulator_timeout_seconds: float = float(
        os.getenv("SIMULATOR_TIMEOUT_SECONDS", "5.0")
    )
    api_base_url: str = os.getenv(
        "COGNISTREAM_API_BASE_URL",
        "http://localhost:8000/api/v1",
    )
    api_timeout_seconds: float = float(
        os.getenv("COGNISTREAM_API_TIMEOUT_SECONDS", "5.0")
    )
    schedule_interval: str = os.getenv("COGNISTREAM_DAG_SCHEDULE", "*/15 * * * *")
    collection_days: int = int(os.getenv("COGNISTREAM_COLLECTION_DAYS", "1"))
    collection_seed: int = int(os.getenv("COGNISTREAM_COLLECTION_SEED", "42"))
    retries: int = int(os.getenv("COGNISTREAM_DAG_RETRIES", "2"))
    retry_delay_minutes: int = int(
        os.getenv("COGNISTREAM_DAG_RETRY_DELAY_MINUTES", "5")
    )


def get_pipeline_config() -> AirflowPipelineConfig:
    """Return a fresh AirflowPipelineConfig reading current environment variables."""
    return AirflowPipelineConfig(
        simulator_base_url=os.getenv(
            "SIMULATOR_BASE_URL",
            os.getenv("COGNISTREAM_SIMULATOR_URL", "http://localhost:8001"),
        ),
        simulator_timeout_seconds=float(
            os.getenv("SIMULATOR_TIMEOUT_SECONDS", "5.0")
        ),
        api_base_url=os.getenv(
            "COGNISTREAM_API_BASE_URL",
            "http://localhost:8000/api/v1",
        ),
        api_timeout_seconds=float(
            os.getenv("COGNISTREAM_API_TIMEOUT_SECONDS", "5.0")
        ),
        schedule_interval=os.getenv("COGNISTREAM_DAG_SCHEDULE", "*/15 * * * *"),
        collection_days=int(os.getenv("COGNISTREAM_COLLECTION_DAYS", "1")),
        collection_seed=int(os.getenv("COGNISTREAM_COLLECTION_SEED", "42")),
        retries=int(os.getenv("COGNISTREAM_DAG_RETRIES", "2")),
        retry_delay_minutes=int(
            os.getenv("COGNISTREAM_DAG_RETRY_DELAY_MINUTES", "5")
        ),
    )

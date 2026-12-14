"""FastAPI application entrypoint for CogniStream."""

from fastapi import FastAPI

from app.api.routes.activities import router as activities_router
from app.api.routes.health import router as health_router
from app.core.config import settings


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.project_name,
        description=settings.project_description,
        version=settings.version,
    )
    application.include_router(health_router)
    application.include_router(activities_router, prefix=settings.api_v1_prefix)
    return application


app = create_application()

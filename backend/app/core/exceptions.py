"""Custom domain exceptions and structured API error handlers."""

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.db.clickhouse import DatabaseConnectionError

logger = logging.getLogger(__name__)


class DuplicateActivityError(Exception):
    """Raised when an activity event with an existing event_id is submitted."""

    def __init__(self, event_id: str) -> None:
        self.event_id = event_id
        super().__init__(
            f"Activity event with event_id '{event_id}' has already been ingested."
        )


class ActivityServiceError(Exception):
    """Raised when an unexpected service-layer error occurs."""


class InvalidDateRangeError(ValueError):
    """Raised when start_date is later than end_date."""

    def __init__(self, start_date: str, end_date: str) -> None:
        self.start_date = start_date
        self.end_date = end_date
        super().__init__(
            f"start_date ({start_date}) must not be later than end_date ({end_date})."
        )


def build_error_payload(
    code: str,
    message: str,
    details: Any = None,
) -> dict[str, Any]:
    """Build a consistent JSON error payload."""
    error_body: dict[str, Any] = {
        "code": code,
        "message": message,
    }
    if details is not None:
        error_body["details"] = details
    return {"error": error_body}


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers for consistent JSON error responses."""

    @app.exception_handler(DuplicateActivityError)
    async def duplicate_activity_handler(
        _request: Request,
        exc: DuplicateActivityError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=build_error_payload(
                code="DUPLICATE_EVENT",
                message=str(exc),
                details={"event_id": exc.event_id},
            ),
        )

    @app.exception_handler(InvalidDateRangeError)
    async def invalid_date_range_handler(
        _request: Request,
        exc: InvalidDateRangeError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=build_error_payload(
                code="INVALID_DATE_RANGE",
                message=str(exc),
                details={
                    "start_date": exc.start_date,
                    "end_date": exc.end_date,
                },
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        encoded_errors = jsonable_encoder(exc.errors())
        formatted_details = [
            {
                "field": ".".join(str(part) for part in err.get("loc", ())),
                "message": err.get("msg", "Invalid value."),
                "type": err.get("type", "validation_error"),
            }
            for err in encoded_errors
        ]
        payload = build_error_payload(
            code="VALIDATION_ERROR",
            message="Request payload validation failed.",
            details=formatted_details,
        )
        payload["detail"] = encoded_errors
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=payload,
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_payload(
                code="HTTP_ERROR",
                message=str(exc.detail),
            ),
        )

    @app.exception_handler(DatabaseConnectionError)
    async def database_connection_handler(
        _request: Request,
        exc: DatabaseConnectionError,
    ) -> JSONResponse:
        logger.error("Database connection error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=build_error_payload(
                code="DATABASE_UNAVAILABLE",
                message="Persistence backend is currently unavailable.",
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logger.exception("Unhandled error processing request: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="An unexpected internal error occurred while processing the request.",
            ),
        )

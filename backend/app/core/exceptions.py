from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AnytimeError(Exception):
    """Base structured domain exception for consistent API error responses."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


def register_exception_handlers(app: FastAPI) -> None:
    """Attach structured exception handlers to the FastAPI application."""

    @app.exception_handler(AnytimeError)
    async def handle_anytime_error(_request: Request, exc: AnytimeError) -> JSONResponse:
        payload: dict[str, Any] = {
            "code": exc.code,
            "message": exc.message,
        }
        if exc.details is not None:
            payload["details"] = exc.details
        return JSONResponse(status_code=exc.status_code, content=payload)

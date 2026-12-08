"""Custom domain exceptions and FastAPI exception handlers."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class GenesisError(Exception):
    """Base application exception."""

    def __init__(self, message: str, status_code: int = 400, code: str = "GENESIS_ERROR"):
        self.message = message
        self.status_code = status_code
        self.code = code
        super().__init__(message)


class NotFoundError(GenesisError):
    def __init__(self, message: str = "Resource not found"):
        super().__init__(message=message, status_code=404, code="NOT_FOUND")


class ForbiddenError(GenesisError):
    def __init__(self, message: str = "Access denied"):
        super().__init__(message=message, status_code=403, code="FORBIDDEN")


class UnauthorizedError(GenesisError):
    def __init__(self, message: str = "Authentication required"):
        super().__init__(message=message, status_code=401, code="UNAUTHORIZED")


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(GenesisError)
    async def genesis_error_handler(_request: Request, exc: GenesisError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

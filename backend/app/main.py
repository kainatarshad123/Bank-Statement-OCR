"""FastAPI application entry point for the Bank Statement OCR API."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.responses import Response
from backend.app.api.routes.auth import router as auth_router

from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.statements import router as statements_router
from backend.app.core.config import get_settings
from backend.app.core.exceptions import ApplicationError
from backend.app.core.logging import configure_logging, get_logger
from backend.app.db.database import create_database_tables
from backend.app.schemas.errors import ApiErrorDetail, ApiErrorResponse

configure_logging()

settings = get_settings()
settings.ensure_storage_directories()

logger = get_logger(__name__)

# Create tables immediately so direct TestClient usage and normal startup
# both have a ready database.
create_database_tables()


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Initialize application resources during startup."""

    logger.info("Verifying database tables.")

    create_database_tables()

    logger.info("Database tables ready.")

    yield

    logger.info("Bank Statement OCR API shutting down.")


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    health_router,
    prefix=settings.api_prefix,
)

app.include_router(
    auth_router,
    prefix=settings.api_prefix,
)

app.include_router(
    statements_router,
    prefix=settings.api_prefix,
)


@app.middleware("http")
async def log_requests(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Log incoming API requests without exposing sensitive content."""

    logger.info(
        "Request started: %s %s",
        request.method,
        request.url.path,
    )

    response = await call_next(request)

    logger.info(
        "Request completed: %s %s -> %s",
        request.method,
        request.url.path,
        response.status_code,
    )

    return response


@app.exception_handler(ApplicationError)
async def handle_application_error(
    request: Request,
    exc: ApplicationError,
) -> JSONResponse:
    """Return a controlled response for known application errors."""

    logger.warning(
        "Application error during %s %s: %s",
        request.method,
        request.url.path,
        exc.code,
    )

    error_response = ApiErrorResponse(
        error=ApiErrorDetail(
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )
    )

    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.model_dump(),
    )


@app.exception_handler(Exception)
async def handle_unexpected_exception(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Return a safe public response for unexpected exceptions."""

    logger.exception(
        "Unhandled exception during %s %s",
        request.method,
        request.url.path,
    )

    error_response = ApiErrorResponse(
        error=ApiErrorDetail(
            code="internal_server_error",
            message="An unexpected error occurred.",
        )
    )

    return JSONResponse(
        status_code=500,
        content=error_response.model_dump(),
    )


@app.get("/")
def get_root() -> dict[str, Any]:
    """Return basic API information."""

    return {
        "service": settings.service_name,
        "version": settings.version,
        "health": f"{settings.api_prefix}/health",
        "docs": "/docs",
    }
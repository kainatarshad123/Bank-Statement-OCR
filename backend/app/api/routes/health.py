from fastapi import APIRouter

from backend.app.core.config import get_settings

router = APIRouter(tags=["Health"])


@router.get("/health")
def get_health() -> dict[str, str]:
    """Return the current API health status."""

    settings = get_settings()

    return {
        "status": "healthy",
        "service": settings.service_name,
        "version": settings.version,
    }
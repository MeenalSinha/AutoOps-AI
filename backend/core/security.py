"""
AutoOps AI - API Key Authentication Middleware
Optional: enabled when API_SECRET_KEY is set in .env.
Clients pass:  X-API-Key: <your-key>
"""

from fastapi import Request, HTTPException, status
from fastapi.security import APIKeyHeader
from core.config import settings
import logging

logger = logging.getLogger(__name__)

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

# Paths that are always public (no auth required)
PUBLIC_PATHS = {"/", "/health", "/docs", "/redoc", "/openapi.json", "/api/system/health"}


async def verify_api_key(request: Request) -> None:
    """
    FastAPI dependency — call in routes that require auth.
    No-op when API_SECRET_KEY is not configured (open API for dev).
    """
    if not settings.auth_enabled:
        return

    if request.url.path in PUBLIC_PATHS:
        return

    provided = request.headers.get("X-API-Key", "")
    if provided != settings.API_SECRET_KEY:
        logger.warning(
            f"Unauthorized request to {request.url.path} "
            f"from {request.client.host if request.client else 'unknown'}"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key. Pass X-API-Key header.",
        )

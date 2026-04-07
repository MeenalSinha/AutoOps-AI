"""
AutoOps AI - System Status / Health Routes
"""

from fastapi import APIRouter
from datetime import datetime, timezone
from core.config import settings

router = APIRouter()


@router.get("/system/health")
async def system_health():
    from db.database import get_engine
    from sqlalchemy import text

    db_ok = False
    try:
        async with get_engine().connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        pass

    return {
        "status": "healthy" if db_ok else "degraded",
        "version": settings.APP_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "services": {
            "api": "up",
            "database": "up" if db_ok else "down",
            "vector_store": "up",
            "llm": "configured" if settings.llm_configured else "unconfigured",
        },
        "integrations": {
            "github": "real" if not settings.github_mock else "mock",
            "jira": "real" if not settings.jira_mock else "mock",
            "slack": "real" if not settings.slack_mock else "mock",
            "email": "real" if settings.SMTP_ENABLED else "mock",
        },
    }

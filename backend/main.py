"""
AutoOps AI - Production FastAPI Application
Multi-agent incident management with WebSocket streaming, rate limiting, auth.
"""

import uuid
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import asyncio

from core.config import settings
from core.logging_config import setup_logging
from core.security import verify_api_key
from api.routes import incidents, agents, status
from db.database import init_db, get_engine
from db.vector_store import init_vector_store

setup_logging()
logger = logging.getLogger(__name__)

limiter = Limiter(key_func=get_remote_address, default_limits=[settings.RATE_LIMIT_DEFAULT])


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("AutoOps AI starting up...")
    settings.validate_on_startup()
    await init_db()
    await init_vector_store()
    logger.info("AutoOps AI ready")
    yield
    logger.info("AutoOps AI shutting down")
    await get_engine().dispose()


app = FastAPI(
    title="AutoOps AI",
    description=(
        "Autonomous Incident, Compliance and Dev Loop System.\n\n"
        "**Multi-agent AI** for production incident management:\n"
        "- 7 specialized agents (Support, Incident, Research, Compliance, Dev, Communication, Memory)\n"
        "- Real-time WebSocket log streaming\n"
        "- Human-in-the-loop approval workflow\n"
        "- GitHub Issues + Jira ticket automation\n"
        "- TF-IDF semantic search + external web search"
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())[:8]
    response = await call_next(request)
    response.headers["X-Request-ID"] = req_id
    return response


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Service"] = "autoops-ai"
    return response


@app.middleware("http")
async def request_size_guard(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > settings.MAX_REQUEST_BODY_SIZE:
        return JSONResponse(status_code=413, content={"detail": "Request body too large"})
    return await call_next(request)


app.include_router(incidents.router, prefix="/api", tags=["Incidents"])
app.include_router(agents.router,    prefix="/api", tags=["Agents"])
app.include_router(status.router,    prefix="/api", tags=["System"])


@app.get("/", tags=["Root"])
async def root():
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "env": settings.ENV,
        "status": "operational",
        "docs": "/docs",
        "llm_configured": settings.llm_configured,
        "auth_enabled": settings.auth_enabled,
        "integrations": {
            "github": "real" if not settings.github_mock else "mock",
            "jira":   "real" if not settings.jira_mock   else "mock",
            "slack":  "real" if not settings.slack_mock  else "mock",
            "email":  "real" if settings.SMTP_ENABLED    else "mock",
        },
        "endpoints": {
            "report_issue":    "POST /api/report-issue",
            "simulate":        "POST /api/simulate-incident",
            "get_status":      "GET  /api/get-status?id={id}",
            "agent_logs":      "GET  /api/agent-logs?id={id}",
            "history":         "GET  /api/incidents-history",
            "detail":          "GET  /api/incidents/{id}/detail",
            "approve":         "POST /api/incidents/{id}/approve",
            "metrics":         "GET  /api/metrics",
            "agents_status":   "GET  /api/agents/status",
            "websocket":       "WS   /ws/incidents/{id}/logs",
        },
    }


@app.get("/health", tags=["System"])
async def health_check():
    from sqlalchemy import text
    db_ok = False
    try:
        async with get_engine().connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception as e:
        logger.error(f"DB health check failed: {e}")
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "up" if db_ok else "down",
        "llm": "configured" if settings.llm_configured else "unconfigured",
        "version": settings.APP_VERSION,
        "env": settings.ENV,
    }


# ── WebSocket: Real-time agent log streaming ──────────────────────────────────
from agents.orchestrator import orchestrator


@app.websocket("/ws/incidents/{incident_id}/logs")
async def ws_incident_logs(websocket: WebSocket, incident_id: str):
    """Real-time agent log streaming. Sends new log entries as they are written."""
    await websocket.accept()
    logger.info(f"WebSocket connected: {incident_id}")
    sent_count = 0
    max_cycles = 180   # 3 minutes max

    try:
        for _ in range(max_cycles):
            state = orchestrator.get_workflow_state(incident_id)
            if state is None:
                await websocket.send_json({"type": "error", "message": f"Incident {incident_id} not found"})
                break

            logs = state.get_logs_as_dicts()
            for entry in logs[sent_count:]:
                await websocket.send_json({"type": "log", "data": entry})
                sent_count += 1

            await websocket.send_json({
                "type": "status",
                "data": {
                    "current_step": state.current_step,
                    "completed_steps": state.completed_steps,
                    "progress_percent": _step_progress(state.current_step),
                    "error": state.error,
                    "approval": state.approval,
                },
            })

            if state.current_step in ("resolved", "failed", "rejected"):
                await websocket.send_json({"type": "complete", "status": state.current_step})
                break

            await asyncio.sleep(1.0)

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {incident_id}")
    except Exception as e:
        logger.error(f"WebSocket error {incident_id}: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass


def _step_progress(step: str) -> int:
    return {
        "received": 5, "support_intake": 15, "classifying": 30,
        "researching": 50, "compliance_check": 65, "awaiting_approval": 70,
        "executing": 80, "communicating": 90, "memory": 95,
        "resolved": 100, "failed": 100, "rejected": 100,
    }.get(step, 0)


@app.exception_handler(404)
async def not_found(request: Request, exc):
    return JSONResponse(status_code=404, content={"detail": "Not found", "path": str(request.url.path)})


@app.exception_handler(500)
async def server_error(request: Request, exc):
    logger.error(f"Unhandled error: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000,
                reload=settings.DEBUG, log_level=settings.LOG_LEVEL.lower())

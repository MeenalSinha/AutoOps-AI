"""
AutoOps AI - Structured JSON Logging
Replaces default text logging with machine-parseable JSON for production.
"""

import logging
import sys
from pythonjsonlogger import jsonlogger
from core.config import settings


class AutoOpsJsonFormatter(jsonlogger.JsonFormatter):
    """Add service metadata to every log record."""

    def add_fields(self, log_record, record, message_dict):
        super().add_fields(log_record, record, message_dict)
        log_record["service"] = "autoops-ai"
        log_record["version"] = settings.APP_VERSION
        log_record["env"] = settings.ENV
        if not log_record.get("level"):
            log_record["level"] = record.levelname


def setup_logging() -> None:
    """Configure structured logging for the entire application."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

    # Remove existing handlers
    for h in root.handlers[:]:
        root.removeHandler(h)

    handler = logging.StreamHandler(sys.stdout)

    if settings.LOG_FORMAT == "json":
        fmt = AutoOpsJsonFormatter(
            fmt="%(asctime)s %(name)s %(levelname)s %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler.setFormatter(fmt)
    else:
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S",
            )
        )

    root.addHandler(handler)

    # Quiet noisy third-party loggers
    for noisy in ("httpx", "sqlalchemy.engine", "uvicorn.access"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

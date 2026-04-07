"""
AutoOps AI - Configuration Settings
Production-grade: all settings from env, validation on startup,
rate limiting config, auth config, WebSocket config.
"""

from pydantic_settings import BaseSettings
from typing import List
import logging

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    # ── Application ──────────────────────────────────────────────
    APP_NAME: str = "AutoOps AI"
    APP_VERSION: str = "1.0.0"
    ENV: str = "production"            # production | staging | development
    DEBUG: bool = False
    LOG_FORMAT: str = "json"           # json | text
    LOG_LEVEL: str = "INFO"

    # ── Security ─────────────────────────────────────────────────
    # Set a real secret in production. Empty = no auth (dev only)
    API_SECRET_KEY: str = ""
    # Comma-separated allowed origins for CORS
    CORS_ORIGINS: str = "*"

    # ── Rate Limiting ─────────────────────────────────────────────
    RATE_LIMIT_REPORT: str = "30/minute"     # POST /report-issue
    RATE_LIMIT_DEFAULT: str = "120/minute"   # all other endpoints

    # ── LLM ──────────────────────────────────────────────────────
    ANTHROPIC_API_KEY: str = ""
    LLM_MODEL: str = "claude-sonnet-4-20250514"
    LLM_MAX_TOKENS: int = 2000
    LLM_TEMPERATURE: float = 0.3
    LLM_MAX_RETRIES: int = 3
    LLM_RETRY_MIN_WAIT: float = 1.0    # seconds
    LLM_RETRY_MAX_WAIT: float = 30.0

    # ── Database ─────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite+aiosqlite:///./autoops.db"

    # ── Vector Store ─────────────────────────────────────────────
    VECTOR_STORE_PATH: str = "./vector_store"

    # ── GitHub ────────────────────────────────────────────────────
    GITHUB_TOKEN: str = "mock_token"
    GITHUB_REPO: str = "org/autoops-repo"

    # ── Jira ──────────────────────────────────────────────────────
    JIRA_URL: str = "https://mock.atlassian.net"
    JIRA_TOKEN: str = "mock_token"
    JIRA_PROJECT: str = "AUTOOPS"

    # ── Slack ─────────────────────────────────────────────────────
    SLACK_WEBHOOK_URL: str = ""

    # ── Email / SMTP ──────────────────────────────────────────────
    SMTP_ENABLED: bool = False
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "autoops@company.com"

    # ── Agent Behaviour ───────────────────────────────────────────
    MAX_AGENT_RETRIES: int = 2
    AGENT_TIMEOUT_SECONDS: int = 90

    # ── Request Limits ────────────────────────────────────────────
    MAX_REQUEST_BODY_SIZE: int = 512 * 1024   # 512 KB

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
        "extra": "ignore",
    }

    # ── Computed properties ───────────────────────────────────────

    @property
    def cors_origins_list(self) -> List[str]:
        if self.CORS_ORIGINS.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def auth_enabled(self) -> bool:
        return bool(self.API_SECRET_KEY)

    @property
    def llm_configured(self) -> bool:
        return bool(self.ANTHROPIC_API_KEY)

    @property
    def github_mock(self) -> bool:
        return not self.GITHUB_TOKEN or self.GITHUB_TOKEN in ("mock_token", "")

    @property
    def jira_mock(self) -> bool:
        return not self.JIRA_TOKEN or self.JIRA_TOKEN in ("mock_token", "")

    @property
    def slack_mock(self) -> bool:
        return not self.SLACK_WEBHOOK_URL

    @property
    def is_production(self) -> bool:
        return self.ENV == "production"

    def validate_on_startup(self) -> None:
        if not self.ANTHROPIC_API_KEY:
            logger.warning(
                "ANTHROPIC_API_KEY not set — LLM calls will fail. "
                "Set it in .env: ANTHROPIC_API_KEY=<your-key>"
            )
        if self.is_production and self.CORS_ORIGINS == "*":
            logger.warning(
                "CORS_ORIGINS=* in production — restrict to your frontend origin. "
                "Set CORS_ORIGINS=https://your-domain.com in .env"
            )
        if self.is_production and not self.auth_enabled:
            logger.warning(
                "API_SECRET_KEY not set — API is open. "
                "Set API_SECRET_KEY in production."
            )
        modes = []
        if self.github_mock:   modes.append("GitHub=mock")
        if self.jira_mock:     modes.append("Jira=mock")
        if self.slack_mock:    modes.append("Slack=mock")
        if not self.SMTP_ENABLED: modes.append("Email=mock")
        if modes:
            logger.info(f"Integration mock modes: {', '.join(modes)}")
        logger.info(f"AutoOps AI v{self.APP_VERSION} | ENV={self.ENV} | Debug={self.DEBUG}")


settings = Settings()

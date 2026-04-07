"""
AutoOps AI - Database Layer
Production-grade: DB indexes, WAL mode for SQLite, lazy engine,
timezone-aware datetimes, Alembic-compatible structure.
"""

from sqlalchemy.ext.asyncio import (
    create_async_engine, AsyncSession, async_sessionmaker, AsyncEngine
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Text, Float, DateTime, Index, event, func
from datetime import datetime, timezone
from typing import Optional
import json
import logging

from core.config import settings

logger = logging.getLogger(__name__)

_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker] = None


def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        connect_args: dict = {}
        if "sqlite" in settings.DATABASE_URL:
            # Enable WAL mode and foreign keys for SQLite
            connect_args = {
                "check_same_thread": False,
                "timeout": 30,
            }
        _engine = create_async_engine(
            settings.DATABASE_URL,
            echo=settings.DEBUG,
            future=True,
            pool_pre_ping=True,       # verify connections before use
            connect_args=connect_args,
        )
    return _engine


def get_session_factory() -> async_sessionmaker:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _session_factory


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class IncidentRecord(Base):
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    incident_type: Mapped[str] = mapped_column(String(50), default="unknown", nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="received", nullable=False)
    reporter: Mapped[str] = mapped_column(String(100), default="anonymous", nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="api", nullable=False)
    risk_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    github_issue_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    jira_ticket_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    resolution_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    agent_logs_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    actions_taken_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    compliance_result_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    research_result_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # ── Indexes for common query patterns ────────────────────────
    __table_args__ = (
        Index("ix_incidents_created_at", "created_at"),
        Index("ix_incidents_severity", "severity"),
        Index("ix_incidents_status", "status"),
        Index("ix_incidents_incident_type", "incident_type"),
        Index("ix_incidents_status_severity", "status", "severity"),
    )

    # ── JSON helpers ─────────────────────────────────────────────

    def get_agent_logs(self) -> list:
        return json.loads(self.agent_logs_json or "[]")

    def set_agent_logs(self, logs: list) -> None:
        self.agent_logs_json = json.dumps(logs, default=str)

    def get_actions_taken(self) -> list:
        return json.loads(self.actions_taken_json or "[]")

    def set_actions_taken(self, actions: list) -> None:
        self.actions_taken_json = json.dumps(actions, default=str)

    def get_compliance_result(self) -> Optional[dict]:
        return json.loads(self.compliance_result_json) if self.compliance_result_json else None

    def set_compliance_result(self, result: dict) -> None:
        self.compliance_result_json = json.dumps(result, default=str)

    def get_research_result(self) -> Optional[dict]:
        return json.loads(self.research_result_json) if self.research_result_json else None

    def set_research_result(self, result: dict) -> None:
        self.research_result_json = json.dumps(result, default=str)


class KnowledgeRecord(Base):
    __tablename__ = "knowledge"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    tags_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(100), default="internal", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


async def get_db():
    """FastAPI dependency — yields an async DB session."""
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def _enable_sqlite_wal(engine: AsyncEngine) -> None:
    """Enable WAL journal mode and foreign keys for SQLite."""
    if "sqlite" not in settings.DATABASE_URL:
        return
    from sqlalchemy import text
    async with engine.begin() as conn:
        await conn.execute(text("PRAGMA journal_mode=WAL"))
        await conn.execute(text("PRAGMA foreign_keys=ON"))
        await conn.execute(text("PRAGMA synchronous=NORMAL"))
        await conn.execute(text("PRAGMA cache_size=-64000"))   # 64 MB cache
        await conn.execute(text("PRAGMA temp_store=MEMORY"))
    logger.info("SQLite WAL mode enabled with performance pragmas")


async def init_db() -> None:
    """Create all tables, indexes, WAL mode, seed data."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await _enable_sqlite_wal(engine)
    logger.info("Database schema created / verified")
    await _seed_knowledge_base()


async def _seed_knowledge_base() -> None:
    """Idempotent seed — only inserts if table is empty."""
    import uuid
    from sqlalchemy import select

    docs = [
        ("Payment Service Runbook",
         "For payment failures: Check Stripe API status, verify webhook endpoints, review CloudWatch logs. "
         "Common fix: restart payment-service pod and clear Redis cache. Error PAYMENT_DECLINED usually "
         "means rate limits or card issuer decline — check Stripe dashboard first.",
         "runbook", '["payment","stripe","outage","checkout"]'),

        ("Database Outage Response",
         "For database outages: Check RDS health dashboard immediately, enable read replica failover, "
         "notify DBA team via PagerDuty. Estimated recovery 15-30 minutes. Run db-health-check.sh. "
         "Connection pool exhaustion: increase max_connections, scale connection pooler.",
         "runbook", '["database","rds","outage","connection","postgres"]'),

        ("Security Incident Policy",
         "All security incidents must be escalated to CISO within 1 hour. Do not share vulnerability "
         "details externally before patch. Preserve logs — do not delete. Isolate affected systems "
         "immediately. Notify Legal if user PII may be affected.",
         "policy", '["security","ciso","vulnerability","escalation","breach"]'),

        ("GDPR / Data Privacy Policy",
         "Any incident involving user PII requires DPO notification within 24 hours internally. "
         "GDPR Article 33 mandates supervisory authority notification within 72 hours of breach discovery. "
         "Anonymize all logs before sharing externally. Card data (PCI) requires QSA notification.",
         "compliance", '["gdpr","pii","privacy","legal","compliance","pci"]'),

        ("API Rate Limiting & Performance",
         "HTTP 429 errors: implement exponential backoff (1s, 2s, 4s, 8s). Check per-client quota. "
         "Fix: increase Redis TTL for rate-limiter keys. Scale API gateway horizontally. "
         "Use circuit breaker pattern to prevent cascade failure.",
         "guide", '["api","performance","rate-limit","429","redis"]'),

        ("Critical P0 Outage Escalation",
         "P0 (complete service outage): page on-call engineer within 5 minutes, create #incident-YYYY-MM-DD "
         "Slack channel, send status page update, start 15-minute stakeholder updates. "
         "Bridge call required if outage exceeds 30 minutes. VP Engineering must be notified.",
         "policy", '["outage","critical","p0","escalation","sla"]'),

        ("Authentication & Session Issues",
         "Auth failures: check JWT secret rotation schedule, verify OAuth provider status page, "
         "review session store (Redis) health. Fix: rotate API keys, clear session cache, "
         "verify JWKS endpoint accessibility. Check token expiry settings.",
         "runbook", '["auth","jwt","oauth","session","token","login"]'),

        ("Memory Leak & OOM Response",
         "High memory / OOM: capture heap dump immediately (jmap / memory_profiler), identify "
         "retention sources, check for unclosed connections or unbounded caches. "
         "Short-term fix: restart affected pod. Long-term: implement object pooling, tune GC.",
         "guide", '["memory","oom","leak","performance","heap","pod"]'),

        ("Kubernetes / Container Deployment",
         "CrashLoopBackOff: check pod logs (kubectl logs -p), describe pod for events. "
         "ImagePullBackOff: verify registry credentials and image tag. "
         "Rollback: kubectl rollout undo deployment/<name>. "
         "Resource limits: check CPU/memory requests vs limits.",
         "runbook", '["kubernetes","k8s","docker","deploy","rollback","pod","container"]'),

        ("Incident Communication Template",
         "Initial: 'We are aware of an issue affecting [feature]. Our team is investigating. ETA TBD.' "
         "Update: 'We have identified the root cause ([cause]) and are implementing a fix. ETA [time].' "
         "Resolution: 'The issue has been resolved at [time]. Affected users: [scope]. RCA to follow.'",
         "template", '["communication","status","template","customer","stakeholder"]'),
    ]

    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(select(KnowledgeRecord).limit(1))
        if result.scalars().first() is not None:
            logger.info("Knowledge base already seeded — skipping")
            return
        for title, content, category, tags_json in docs:
            session.add(KnowledgeRecord(
                id=str(uuid.uuid4()),
                title=title,
                content=content,
                category=category,
                tags_json=tags_json,
                source="internal",
            ))
        await session.commit()
        logger.info(f"Seeded {len(docs)} knowledge base documents")

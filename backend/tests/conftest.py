"""
AutoOps AI - Test Configuration
Uses in-memory SQLite + mocked LLM for fast, isolated tests.
"""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch
import os

# Use in-memory DB for tests
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("ENV", "test")

from main import app
from db.database import init_db, get_session_factory, Base, get_engine


@pytest_asyncio.fixture(scope="function")
async def db_session():
    """Fresh in-memory database for each test."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = get_session_factory()
    async with factory() as session:
        yield session
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session):
    """Async test client with mocked LLM."""
    mock_llm_response = {
        "incident_type": "bug",
        "severity": "high",
        "confidence": 0.9,
        "classification_reason": "Test classification",
        "risk_score": 7.0,
        "suggested_labels": ["bug", "high"],
        "affected_components": ["payment-service"],
        "solutions": ["Check logs", "Restart service"],
        "root_cause_hypothesis": "Service crash",
        "estimated_resolution_time": "30 minutes",
        "requires_escalation": False,
        "escalation_reason": "",
        "confidence": 0.85,
        "references": ["Payment Service Runbook"],
        "passed": True,
        "compliance_score": 8.5,
        "flags": [],
        "blocked_actions": [],
        "required_notifications": [],
        "risk_score": 6.0,
        "risk_factors": [],
        "risk_recommendation": "Proceed",
        "data_privacy_concerns": False,
        "requires_legal_review": False,
        "github_title": "Test incident",
        "github_body": "Test body",
        "jira_summary": "Test issue",
        "jira_description": "Test description",
        "jira_issue_type": "Bug",
        "jira_priority": "High",
        "labels": ["bug"],
        "code_fix_suggestion": None,
        "acceptance_criteria": ["Issue resolved"],
        "slack_message": "Test incident detected",
        "email_subject": "Test incident",
        "email_body": "Test email body",
        "resolution_summary": "Test resolved",
        "public_status_update": "Investigating",
        "extracted_title": "Test incident title",
        "extracted_summary": "Test summary",
        "user_impact": "Some users affected",
        "urgency_signals": ["production"],
        "structured_data": {},
        "requires_immediate_action": True,
        "postmortem_summary": "Test postmortem",
        "timeline": ["Event 1"],
        "root_cause": "Root cause",
        "contributing_factors": ["Factor 1"],
        "lessons_learned": ["Lesson 1"],
        "action_items": [{"item": "Fix it", "owner": "Team", "priority": "high"}],
        "prevention_steps": ["Monitor better"],
        "severity_justified": True,
        "mean_time_to_detect": "5 minutes",
        "mean_time_to_resolve": "30 minutes",
    }

    with patch("services.llm_client.llm_client.complete_json", new_callable=AsyncMock) as mock_llm:
        mock_llm.return_value = mock_llm_response
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            yield ac

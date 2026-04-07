"""AutoOps AI - Model Validation Tests"""

import pytest
from datetime import datetime, timezone
from pydantic import ValidationError
from core.models import ReportIssueRequest, WorkflowState, AgentLog, AgentRole, AgentStatus


def test_report_issue_valid():
    r = ReportIssueRequest(
        title="Database connection pool exhausted",
        description="All endpoints returning 500. DB max connections reached.",
        source="monitoring",
        reporter="datadog",
    )
    assert r.title == "Database connection pool exhausted"
    assert r.source == "monitoring"


def test_report_issue_title_too_short():
    with pytest.raises(ValidationError):
        ReportIssueRequest(title="Bug", description="Something went wrong here.")


def test_report_issue_description_too_short():
    with pytest.raises(ValidationError):
        ReportIssueRequest(title="Valid incident title", description="short")


def test_report_issue_invalid_source_normalized():
    r = ReportIssueRequest(
        title="Some valid title",
        description="Description that is long enough.",
        source="invalid_source",
    )
    assert r.source == "api"  # normalized to default


def test_workflow_state_mutable():
    state = WorkflowState(incident_id="TEST01", current_step="received")
    state.data["incident_type"] = "bug"
    state.completed_steps.append("classification")
    assert state.data["incident_type"] == "bug"
    assert "classification" in state.completed_steps


def test_agent_log_serialization():
    log = AgentLog(
        agent=AgentRole.INCIDENT,
        status=AgentStatus.COMPLETED,
        message="Test log",
        timestamp=datetime.now(timezone.utc),
        data={"key": "value"},
    )
    d = log.to_dict()
    assert d["agent"] == "incident"
    assert d["status"] == "completed"
    assert d["message"] == "Test log"
    assert isinstance(d["data"], dict)

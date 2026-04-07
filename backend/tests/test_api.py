"""
AutoOps AI - API Integration Tests
Tests all major endpoints and validates response schemas.
"""

import pytest
import pytest_asyncio
import asyncio
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_root(client):
    r = await client.get("/")
    assert r.status_code == 200
    data = r.json()
    assert data["service"] == "AutoOps AI"
    assert "version" in data
    assert "integrations" in data


@pytest.mark.asyncio
async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert "status" in data
    assert "database" in data


@pytest.mark.asyncio
async def test_report_issue_success(client):
    r = await client.post("/api/report-issue", json={
        "title": "Payment service returning 503 errors on checkout",
        "description": "Users cannot complete checkout. Stripe webhook failures. Error rate 18%.",
        "source": "monitoring",
        "reporter": "alertmanager",
    })
    assert r.status_code == 200
    data = r.json()
    assert "incident_id" in data
    assert len(data["incident_id"]) == 8
    assert data["status"] == "received"
    assert "tracking_url" in data
    assert "websocket_url" in data


@pytest.mark.asyncio
async def test_report_issue_validation_short_title(client):
    r = await client.post("/api/report-issue", json={
        "title": "Bug",  # too short (< 5 chars)
        "description": "Something went wrong",
    })
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_report_issue_validation_short_description(client):
    r = await client.post("/api/report-issue", json={
        "title": "Valid title here",
        "description": "Short",  # too short (< 10 chars)
    })
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_get_status_not_found(client):
    r = await client.get("/api/get-status?id=NOTEXIST")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_agent_logs_not_found(client):
    r = await client.get("/api/agent-logs?id=NOTEXIST")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_incidents_history_empty(client):
    r = await client.get("/api/incidents-history")
    assert r.status_code == 200
    data = r.json()
    assert "items" in data
    assert "total" in data
    assert isinstance(data["items"], list)
    assert "has_more" in data


@pytest.mark.asyncio
async def test_incidents_history_pagination_validation(client):
    r = await client.get("/api/incidents-history?limit=200")  # over max
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_agents_status(client):
    r = await client.get("/api/agents/status")
    assert r.status_code == 200
    data = r.json()
    assert "agents" in data
    assert len(data["agents"]) == 7
    assert "system" in data
    assert "distribution" in data


@pytest.mark.asyncio
async def test_system_health(client):
    r = await client.get("/api/system/health")
    assert r.status_code == 200
    data = r.json()
    assert "services" in data
    assert "integrations" in data


@pytest.mark.asyncio
async def test_incident_detail_not_found(client):
    r = await client.get("/api/incidents/NOTEXIST/detail")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_full_workflow(client):
    """End-to-end: submit → poll status → check detail."""
    # Submit
    r = await client.post("/api/report-issue", json={
        "title": "Critical database connection pool exhausted in production",
        "description": "All API endpoints return 500. DB connection pool at max capacity. "
                       "Error: too many connections. Started at 14:30 UTC. All users affected.",
        "source": "monitoring",
        "reporter": "datadog",
    })
    assert r.status_code == 200
    incident_id = r.json()["incident_id"]

    # Give async workflow a moment to start
    await asyncio.sleep(0.1)

    # Poll status
    r2 = await client.get(f"/api/get-status?id={incident_id}")
    assert r2.status_code == 200
    status_data = r2.json()
    assert status_data["incident_id"] == incident_id
    assert "progress_percent" in status_data
    assert isinstance(status_data["progress_percent"], int)

    # Check logs endpoint
    r3 = await client.get(f"/api/agent-logs?id={incident_id}")
    assert r3.status_code == 200
    assert "logs" in r3.json()

    # Check history includes it
    r4 = await client.get("/api/incidents-history")
    assert r4.status_code == 200
    ids = [i["incident_id"] for i in r4.json()["items"]]
    assert incident_id in ids

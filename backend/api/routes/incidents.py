"""
AutoOps AI - Incidents API Routes
Includes: simulate, approve, metrics, all CRUD endpoints.
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from datetime import datetime, timezone
from typing import Optional
import random

from core.models import ReportIssueRequest, SimulateIncidentRequest, ApprovalRequest, ApprovalDecision
from core.security import verify_api_key
from db.database import get_db, IncidentRecord
from agents.orchestrator import orchestrator

router = APIRouter()

STEP_PROGRESS = {
    "received": 5, "support_intake": 15, "classifying": 30,
    "researching": 50, "compliance_check": 65, "awaiting_approval": 70,
    "executing": 80, "communicating": 90, "memory": 95,
    "resolved": 100, "failed": 100, "rejected": 100,
}
STEP_AGENT = {
    "support_intake": "support", "classifying": "incident",
    "researching": "research", "compliance_check": "compliance",
    "awaiting_approval": "compliance", "executing": "dev_execution",
    "communicating": "communication", "memory": "memory",
}

# Pre-built demo scenarios for hackathon demo
DEMO_SCENARIOS = {
    "payment_failure": {
        "title": "Payment service returning 503 errors — checkout completely broken",
        "description": (
            "All users are unable to complete purchases. Stripe webhook delivery failures spiked "
            "at 14:30 UTC. Error rate jumped from 0.1% to 23%. Revenue impact: $2,400/minute. "
            "Error logs show: ConnectionTimeoutError connecting to payment-service:8080. "
            "Redis cache shows payment-service last heartbeat 8 minutes ago."
        ),
        "source": "monitoring",
        "reporter": "datadog-alert",
    },
    "critical_outage": {
        "title": "CRITICAL: Production API completely down — 100% error rate across all endpoints",
        "description": (
            "All API endpoints returning HTTP 503 since 09:15 UTC. Database connection pool exhausted. "
            "Error: 'too many connections' in postgres logs. All 10,000 active users affected. "
            "Kubernetes shows all payment-service pods in CrashLoopBackOff state. "
            "SLA breach in 12 minutes. VP Engineering notified via PagerDuty."
        ),
        "source": "monitoring",
        "reporter": "pagerduty",
    },
    "security_breach": {
        "title": "Unauthorized access attempts — possible credential stuffing attack",
        "description": (
            "Security monitoring detected 2,400 failed login attempts in 10 minutes from IP range 185.x.x.x. "
            "12 user accounts may be compromised. Suspicious successful logins from unusual geolocations. "
            "User PII potentially at risk. GDPR 72-hour notification window may apply. "
            "WAF logs show pattern consistent with credential stuffing."
        ),
        "source": "security",
        "reporter": "cloudflare-waf",
    },
    "performance_degradation": {
        "title": "API response times degraded 400% — P99 latency exceeds 8 seconds",
        "description": (
            "P50 response time: 2.1s (normal: 180ms). P99: 8.4s (SLA threshold: 2s). "
            "Datadog APM traces show bottleneck in user-service database queries. "
            "N+1 query pattern detected in /api/users/profile endpoint. "
            "CPU usage normal (35%), memory normal (62%). Issue started after deploy at 11:00 UTC."
        ),
        "source": "monitoring",
        "reporter": "datadog-apm",
    },
    "random": None,  # Randomly pick from above
}


@router.post("/report-issue")
async def report_issue(request: ReportIssueRequest, _auth=Depends(verify_api_key)):
    """Submit incident for automated multi-agent processing."""
    incident_id = await orchestrator.process_incident(request)
    return {
        "incident_id": incident_id,
        "message": "Incident received — multi-agent workflow started",
        "status": "received",
        "tracking_url": f"/api/get-status?id={incident_id}",
        "logs_url": f"/api/agent-logs?id={incident_id}",
        "detail_url": f"/api/incidents/{incident_id}/detail",
        "websocket_url": f"/ws/incidents/{incident_id}/logs",
        "approval_url": f"/api/incidents/{incident_id}/approve",
    }


@router.post("/simulate-incident")
async def simulate_incident(request: SimulateIncidentRequest, _auth=Depends(verify_api_key)):
    """
    Proactive monitoring simulation — trigger a pre-built demo scenario.
    Perfect for hackathon demos. Scenarios: payment_failure, critical_outage,
    security_breach, performance_degradation, random.
    """
    scenario_key = request.scenario
    if scenario_key == "random":
        scenario_key = random.choice(["payment_failure", "critical_outage",
                                       "security_breach", "performance_degradation"])

    scenario = DEMO_SCENARIOS.get(scenario_key)
    if not scenario:
        raise HTTPException(status_code=400, detail=f"Unknown scenario: {scenario_key}")

    report_request = ReportIssueRequest(
        title=scenario["title"],
        description=scenario["description"],
        source=request.source or scenario["source"],
        reporter=scenario["reporter"],
        require_approval=not request.auto_approve,
        metadata={"simulated": True, "scenario": scenario_key},
    )

    incident_id = await orchestrator.process_incident(report_request)
    return {
        "incident_id": incident_id,
        "scenario": scenario_key,
        "message": f"Simulated '{scenario_key}' incident started",
        "auto_approve": request.auto_approve,
        "tracking_url": f"/api/get-status?id={incident_id}",
        "detail_url": f"/api/incidents/{incident_id}/detail",
        "websocket_url": f"/ws/incidents/{incident_id}/logs",
    }


@router.get("/incidents/{incident_id}/approve")
async def get_approval_status(incident_id: str, _auth=Depends(verify_api_key)):
    """Get current approval status for a paused workflow."""
    state = orchestrator.get_workflow_state(incident_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found or not active")
    return {
        "incident_id": incident_id,
        "current_step": state.current_step,
        "approval": state.approval,
        "awaiting_approval": state.current_step == "awaiting_approval",
        "severity": state.data.get("severity"),
        "risk_score": state.data.get("risk_score"),
        "incident_type": state.data.get("incident_type"),
        "compliance_flags": (state.data.get("compliance") or {}).get("flags", []),
        "suggested_solutions": (state.data.get("research") or {}).get("suggested_solutions", [])[:3],
    }


@router.post("/incidents/{incident_id}/approve")
async def submit_approval(incident_id: str, request: ApprovalRequest, _auth=Depends(verify_api_key)):
    """
    Human-in-the-loop: approve or reject a paused workflow.
    Decision: approved | rejected
    """
    success = await orchestrator.submit_approval(
        incident_id=incident_id,
        decision=request.decision,
        reviewer=request.reviewer,
        notes=request.notes,
    )
    if not success:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot submit approval: incident '{incident_id}' is not awaiting approval"
        )
    return {
        "incident_id": incident_id,
        "decision": request.decision.value,
        "reviewer": request.reviewer,
        "notes": request.notes,
        "message": f"Workflow {'will continue' if request.decision == ApprovalDecision.APPROVED else 'has been rejected'}",
    }


@router.get("/get-status")
async def get_status(
    id: str = Query(..., min_length=1, max_length=36),
    db: AsyncSession = Depends(get_db),
    _auth=Depends(verify_api_key),
):
    state = orchestrator.get_workflow_state(id)
    result = await db.execute(select(IncidentRecord).where(IncidentRecord.id == id))
    record = result.scalars().first()

    if not state and not record:
        raise HTTPException(status_code=404, detail=f"Incident '{id}' not found")

    if state:
        step = state.current_step
        return {
            "incident_id": id,
            "status": record.status if record else step,
            "severity": state.data.get("severity"),
            "incident_type": state.data.get("incident_type"),
            "current_agent": STEP_AGENT.get(step),
            "progress_percent": STEP_PROGRESS.get(step, 0),
            "last_update": datetime.now(timezone.utc).isoformat(),
            "summary": f"Step: {step.replace('_', ' ').title()}",
            "completed_steps": state.completed_steps,
            "error": state.error,
            "approval": state.approval,
            "github_url": (state.data.get("github_issue") or {}).get("html_url"),
            "jira_url": (state.data.get("jira_ticket") or {}).get("url"),
        }

    return {
        "incident_id": id,
        "status": record.status,
        "severity": record.severity,
        "incident_type": record.incident_type,
        "current_agent": None,
        "progress_percent": 100 if record.status in ("resolved", "failed", "rejected") else 50,
        "last_update": record.updated_at.isoformat(),
        "summary": record.resolution_summary or f"Status: {record.status}",
        "completed_steps": [],
        "error": None,
        "approval": None,
        "github_url": record.github_issue_url,
        "jira_url": record.jira_ticket_url,
    }


@router.get("/agent-logs")
async def get_agent_logs(
    id: str = Query(..., min_length=1, max_length=36),
    db: AsyncSession = Depends(get_db),
    _auth=Depends(verify_api_key),
):
    state = orchestrator.get_workflow_state(id)
    if state:
        logs = state.get_logs_as_dicts()
        return {
            "incident_id": id,
            "logs": logs,
            "total_logs": len(logs),
            "data_snapshot": {
                "incident_type": state.data.get("incident_type"),
                "severity": state.data.get("severity"),
                "risk_score": state.data.get("risk_score"),
                "github_url": (state.data.get("github_issue") or {}).get("html_url"),
                "jira_url": (state.data.get("jira_ticket") or {}).get("url"),
                "compliance_passed": (state.data.get("compliance") or {}).get("passed"),
                "solutions_count": len((state.data.get("research") or {}).get("suggested_solutions", [])),
                "external_results": len((state.data.get("research") or {}).get("external_results", [])),
                "postmortem": (state.data.get("postmortem") or {}).get("postmortem_summary"),
                "approval": state.approval,
            },
        }

    result = await db.execute(select(IncidentRecord).where(IncidentRecord.id == id))
    record = result.scalars().first()
    if not record:
        raise HTTPException(status_code=404, detail=f"Incident '{id}' not found")

    cr = record.get_compliance_result() or {}
    rr = record.get_research_result() or {}
    return {
        "incident_id": id,
        "logs": record.get_agent_logs(),
        "total_logs": len(record.get_agent_logs()),
        "data_snapshot": {
            "incident_type": record.incident_type,
            "severity": record.severity,
            "risk_score": record.risk_score,
            "github_url": record.github_issue_url,
            "jira_url": record.jira_ticket_url,
            "compliance_passed": cr.get("passed"),
            "solutions_count": len(rr.get("suggested_solutions", [])),
            "external_results": len(rr.get("external_results", [])),
        },
    }


@router.get("/incidents-history")
async def get_incidents_history(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    severity: Optional[str] = Query(default=None),
    incident_type: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _auth=Depends(verify_api_key),
):
    filters = []
    if severity:      filters.append(IncidentRecord.severity == severity)
    if incident_type: filters.append(IncidentRecord.incident_type == incident_type)
    if status:        filters.append(IncidentRecord.status == status)

    count_q = select(func.count(IncidentRecord.id))
    for f in filters: count_q = count_q.where(f)
    total = (await db.execute(count_q)).scalar_one()

    data_q = select(IncidentRecord).order_by(desc(IncidentRecord.created_at))
    for f in filters: data_q = data_q.where(f)
    records = (await db.execute(data_q.offset(offset).limit(limit))).scalars().all()

    return {
        "items": [{
            "incident_id": r.id, "title": r.title,
            "incident_type": r.incident_type, "severity": r.severity,
            "status": r.status, "reporter": r.reporter, "source": r.source,
            "risk_score": r.risk_score,
            "github_issue_url": r.github_issue_url, "jira_ticket_url": r.jira_ticket_url,
            "resolution_summary": r.resolution_summary,
            "created_at": r.created_at.isoformat(),
            "updated_at": r.updated_at.isoformat(),
            "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
        } for r in records],
        "total": total, "limit": limit, "offset": offset,
        "has_more": (offset + limit) < total,
        "filters": {"severity": severity, "incident_type": incident_type, "status": status},
    }


@router.get("/incidents/{incident_id}/detail")
async def get_incident_detail(
    incident_id: str,
    db: AsyncSession = Depends(get_db),
    _auth=Depends(verify_api_key),
):
    state = orchestrator.get_workflow_state(incident_id)
    result = await db.execute(select(IncidentRecord).where(IncidentRecord.id == incident_id))
    record = result.scalars().first()

    if not state and not record:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found")

    if state:
        return {
            "incident_id": incident_id,
            "title": state.data.get("title"),
            "description": state.data.get("description"),
            "incident_type": state.data.get("incident_type", "unknown"),
            "severity": state.data.get("severity", "medium"),
            "status": state.current_step,
            "reporter": state.data.get("reporter"),
            "source": state.data.get("source"),
            "risk_score": state.data.get("risk_score"),
            "agent_logs": state.get_logs_as_dicts(),
            "actions_taken": state.data.get("actions_taken", []),
            "compliance": state.data.get("compliance"),
            "research": state.data.get("research"),
            "github_issue": state.data.get("github_issue"),
            "jira_ticket": state.data.get("jira_ticket"),
            "code_fix": state.data.get("code_fix"),
            "postmortem": state.data.get("postmortem"),
            "resolution_summary": state.data.get("resolution_summary"),
            "public_status_update": state.data.get("public_status_update"),
            "completed_steps": state.completed_steps,
            "routing_decisions": state.data.get("routing_decisions", []),
            "error": state.error,
            "approval": state.approval,
            "simulated": state.data.get("metadata", {}).get("simulated", False),
            "created_at": None, "updated_at": None, "resolved_at": None,
        }

    return {
        "incident_id": incident_id,
        "title": record.title, "description": record.description,
        "incident_type": record.incident_type, "severity": record.severity,
        "status": record.status, "reporter": record.reporter, "source": record.source,
        "risk_score": record.risk_score,
        "agent_logs": record.get_agent_logs(),
        "actions_taken": record.get_actions_taken(),
        "compliance": record.get_compliance_result(),
        "research": record.get_research_result(),
        "github_issue": {"html_url": record.github_issue_url} if record.github_issue_url else None,
        "jira_ticket": {"url": record.jira_ticket_url} if record.jira_ticket_url else None,
        "postmortem": None, "resolution_summary": record.resolution_summary,
        "public_status_update": None, "completed_steps": [], "error": None, "approval": None,
        "simulated": False,
        "created_at": record.created_at.isoformat(),
        "updated_at": record.updated_at.isoformat(),
        "resolved_at": record.resolved_at.isoformat() if record.resolved_at else None,
    }


@router.get("/metrics")
async def get_metrics(db: AsyncSession = Depends(get_db), _auth=Depends(verify_api_key)):
    """Prometheus-compatible metrics + system statistics."""
    all_workflows = orchestrator.get_all_workflows()
    active = sum(1 for s in all_workflows.values() if s.current_step not in ("resolved","failed","rejected"))
    awaiting = sum(1 for s in all_workflows.values() if s.current_step == "awaiting_approval")

    total = (await db.execute(select(func.count(IncidentRecord.id)))).scalar_one()
    resolved = (await db.execute(
        select(func.count(IncidentRecord.id)).where(IncidentRecord.status == "resolved"))).scalar_one()
    failed = (await db.execute(
        select(func.count(IncidentRecord.id)).where(IncidentRecord.status == "failed"))).scalar_one()

    sev_rows = (await db.execute(
        select(IncidentRecord.severity, func.count(IncidentRecord.id)).group_by(IncidentRecord.severity)
    )).all()
    type_rows = (await db.execute(
        select(IncidentRecord.incident_type, func.count(IncidentRecord.id)).group_by(IncidentRecord.incident_type)
    )).all()

    return {
        "counters": {
            "incidents_total": total,
            "incidents_resolved": resolved,
            "incidents_failed": failed,
            "incidents_active": active,
            "incidents_awaiting_approval": awaiting,
        },
        "resolution_rate": round(resolved / total, 3) if total > 0 else 0,
        "failure_rate": round(failed / total, 3) if total > 0 else 0,
        "by_severity": {row[0]: row[1] for row in sev_rows},
        "by_type": {row[0]: row[1] for row in type_rows},
        "agents": orchestrator.get_agent_statuses(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

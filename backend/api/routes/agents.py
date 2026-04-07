"""
AutoOps AI - Agents Status Routes
Fixed: proper COUNT query, timezone-aware datetime, consistent response.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime, timezone

from db.database import get_db, IncidentRecord
from agents.orchestrator import orchestrator

router = APIRouter()


@router.get("/agents/status")
async def get_agents_status(db: AsyncSession = Depends(get_db)):
    """Get status of all agents and system-wide metrics."""
    agent_statuses = orchestrator.get_agent_statuses()
    all_workflows = orchestrator.get_all_workflows()

    active_count = sum(
        1 for s in all_workflows.values()
        if s.current_step not in ("resolved", "failed")
    )

    # Efficient DB stats using COUNT queries
    total_result = await db.execute(select(func.count(IncidentRecord.id)))
    total = total_result.scalar_one()

    resolved_result = await db.execute(
        select(func.count(IncidentRecord.id)).where(IncidentRecord.status == "resolved")
    )
    resolved = resolved_result.scalar_one()

    failed_result = await db.execute(
        select(func.count(IncidentRecord.id)).where(IncidentRecord.status == "failed")
    )
    failed = failed_result.scalar_one()

    # Severity distribution
    sev_result = await db.execute(
        select(IncidentRecord.severity, func.count(IncidentRecord.id))
        .group_by(IncidentRecord.severity)
    )
    severity_dist = {row[0]: row[1] for row in sev_result.all()}

    # Type distribution
    type_result = await db.execute(
        select(IncidentRecord.incident_type, func.count(IncidentRecord.id))
        .group_by(IncidentRecord.incident_type)
    )
    type_dist = {row[0]: row[1] for row in type_result.all()}

    system_health = "operational"
    if total > 0 and failed / total > 0.3:
        system_health = "degraded"
    elif total > 0 and failed / total > 0.5:
        system_health = "critical"

    return {
        "agents": agent_statuses,
        "system": {
            "total_incidents_processed": total,
            "active_incidents": active_count,
            "resolved_incidents": resolved,
            "failed_incidents": failed,
            "system_health": system_health,
            "uptime": "N/A",
        },
        "distribution": {
            "by_severity": severity_dist,
            "by_type": type_dist,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

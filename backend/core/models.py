"""
AutoOps AI - Core Data Models and Schemas
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any
from enum import Enum
from datetime import datetime, timezone
import uuid


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class IncidentType(str, Enum):
    BUG = "bug"
    OUTAGE = "outage"
    FEATURE = "feature"
    COMPLIANCE_RISK = "compliance_risk"
    PERFORMANCE = "performance"
    SECURITY = "security"
    UNKNOWN = "unknown"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class IncidentStatus(str, Enum):
    RECEIVED = "received"
    CLASSIFYING = "classifying"
    RESEARCHING = "researching"
    COMPLIANCE_CHECK = "compliance_check"
    AWAITING_APPROVAL = "awaiting_approval"   # Human-in-the-loop
    EXECUTING = "executing"
    COMMUNICATING = "communicating"
    RESOLVED = "resolved"
    FAILED = "failed"
    REJECTED = "rejected"                     # Human rejected


class AgentRole(str, Enum):
    ORCHESTRATOR = "orchestrator"
    INCIDENT = "incident"
    SUPPORT = "support"
    RESEARCH = "research"
    COMPLIANCE = "compliance"
    DEV_EXECUTION = "dev_execution"
    COMMUNICATION = "communication"
    MEMORY = "memory"


class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    WAITING = "waiting"


class ApprovalDecision(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


# ── Request/Response Models ────────────────────────────────────────

class ReportIssueRequest(BaseModel):
    title: str = Field(..., min_length=5, max_length=200)
    description: str = Field(..., min_length=10, max_length=10000)
    source: str = Field(default="api")
    reporter: Optional[str] = Field(default="anonymous", max_length=100)
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)
    require_approval: bool = Field(default=False, description="Pause for human review before execution")

    @field_validator("title", "description")
    @classmethod
    def sanitize_text(cls, v: str) -> str:
        return v.strip()

    @field_validator("source")
    @classmethod
    def validate_source(cls, v: str) -> str:
        allowed = {"api", "slack", "email", "web", "monitoring", "pagerduty", "datadog", "simulated"}
        return v.lower().strip() if v.lower().strip() in allowed else "api"


class SimulateIncidentRequest(BaseModel):
    scenario: str = Field(default="payment_failure",
        description="payment_failure | critical_outage | security_breach | performance_degradation | random")
    source: str = Field(default="monitoring")
    auto_approve: bool = Field(default=True)


class ApprovalRequest(BaseModel):
    decision: ApprovalDecision
    reviewer: str = Field(default="human-reviewer")
    notes: Optional[str] = Field(default=None)


class AgentLog(BaseModel):
    agent: AgentRole
    status: AgentStatus
    message: str
    timestamp: datetime
    data: Optional[Dict[str, Any]] = None
    duration_ms: Optional[int] = None

    model_config = {"frozen": False}

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump(mode="json")


class WorkflowState(BaseModel):
    incident_id: str
    current_step: str
    completed_steps: List[str] = Field(default_factory=list)
    agent_logs: List[AgentLog] = Field(default_factory=list)
    data: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None
    retry_count: int = 0
    approval: Optional[Dict[str, Any]] = None  # Human-in-the-loop state

    model_config = {"arbitrary_types_allowed": True}

    def get_logs_as_dicts(self) -> List[Dict[str, Any]]:
        return [log.to_dict() for log in self.agent_logs]

    def set_approval_pending(self, reason: str):
        self.approval = {
            "status": ApprovalDecision.PENDING.value,
            "reason": reason,
            "requested_at": utcnow().isoformat(),
            "decided_at": None,
            "reviewer": None,
            "notes": None,
        }

    def set_approval_decision(self, decision: ApprovalDecision, reviewer: str, notes: str = None):
        if self.approval:
            self.approval["status"] = decision.value
            self.approval["decided_at"] = utcnow().isoformat()
            self.approval["reviewer"] = reviewer
            self.approval["notes"] = notes

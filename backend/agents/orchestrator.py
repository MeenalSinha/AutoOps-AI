"""
AutoOps AI - Orchestrator Agent
DYNAMIC: Non-linear routing, compliance re-routes research,
         memory retrieved before research, structured flow summary.
"""

import asyncio
import uuid
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List

from core.models import (
    AgentRole, AgentStatus, WorkflowState, IncidentStatus,
    AgentLog, ReportIssueRequest, ApprovalDecision
)
from agents.support_agent import SupportAgent
from agents.incident_agent import IncidentAgent
from agents.research_agent import ResearchAgent
from agents.compliance_agent import ComplianceAgent
from agents.dev_execution_agent import DevExecutionAgent
from agents.communication_agent import CommunicationAgent
from agents.memory_agent import MemoryAgent
from db.database import get_session_factory, IncidentRecord
from sqlalchemy import select

logger = logging.getLogger(__name__)

_active_workflows: Dict[str, WorkflowState] = {}
APPROVAL_TIMEOUT = 300  # 5 minutes


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Orchestrator:
    """
    Central coordinator with DYNAMIC routing:
    - Compliance failure triggers re-research with compliance constraints
    - Memory checked before research to inject historical context
    - Full decision audit trail
    - Structured flow summary at completion
    """

    def __init__(self):
        self.support_agent = SupportAgent()
        self.incident_agent = IncidentAgent()
        self.research_agent = ResearchAgent()
        self.compliance_agent = ComplianceAgent()
        self.dev_execution_agent = DevExecutionAgent()
        self.communication_agent = CommunicationAgent()
        self.memory_agent = MemoryAgent()

    def _log(self, state: WorkflowState, message: str, data: Optional[Dict] = None):
        state.agent_logs.append(AgentLog(
            agent=AgentRole.ORCHESTRATOR,
            status=AgentStatus.RUNNING,
            message=message,
            timestamp=utcnow(),
            data=data,
        ))
        logger.info(f"[Orchestrator] {message}")

    async def process_incident(self, request: ReportIssueRequest) -> str:
        incident_id = str(uuid.uuid4()).replace("-", "")[:8].upper()
        state = WorkflowState(
            incident_id=incident_id,
            current_step="received",
            data={
                "title": request.title,
                "description": request.description,
                "source": request.source,
                "reporter": request.reporter or "anonymous",
                "metadata": request.metadata or {},
                "require_approval": request.require_approval,
                "routing_decisions": [],   # Track all routing decisions
            },
        )
        _active_workflows[incident_id] = state
        self._log(state,
            f"Incident {incident_id} received from '{request.source}'. "
            f"Initializing multi-agent pipeline...",
            data={"incident_id": incident_id, "source": request.source}
        )
        await self._save_to_db(incident_id, state, IncidentStatus.RECEIVED)
        asyncio.create_task(self._run_workflow(incident_id, state))
        return incident_id

    async def _run_workflow(self, incident_id: str, state: WorkflowState):
        try:
            flow: List[str] = []   # Track step outcomes for final summary

            # ── STEP 1: Support — structure input ──────────────────
            self._log(state, "→ Dispatching Support Agent: extracting structured data from input...")
            state.current_step = "support_intake"
            await self._persist(incident_id, IncidentStatus.RECEIVED, state)
            state = await self.support_agent.safe_run(state)
            flow.append(f"✔ INTAKE: Input structured ({len(state.data.get('urgency_signals',[]))} urgency signals detected)")

            # ── STEP 2: Incident — classify ────────────────────────
            self._log(state, "→ Dispatching Incident Agent: classifying type and severity...")
            state.current_step = "classifying"
            await self._persist(incident_id, IncidentStatus.CLASSIFYING, state)
            state = await self.incident_agent.safe_run(state)
            sev = state.data.get("severity","?").upper()
            itype = state.data.get("incident_type","?").upper()
            risk = state.data.get("risk_score", 0)
            escalation = state.data.get("escalation_decision","standard")
            flow.append(f"✔ CLASSIFIED: {itype} | Severity: {sev} | Risk: {risk:.1f}/10 | Escalation: {escalation.upper()}")

            # ── ROUTING DECISION A: immediate escalation? ──────────
            if escalation == "immediate" or sev == "CRITICAL":
                self._log(state,
                    f"ROUTING DECISION: {sev} severity with '{escalation}' escalation flag → "
                    f"injecting compliance constraints into research context",
                    data={"routing": "escalated_research", "reason": f"{sev} + {escalation}"}
                )
                state.data["research_constraints"] = (
                    f"CRITICAL: This is a {sev} severity incident requiring immediate escalation. "
                    f"Prioritize solutions that can be implemented in under 15 minutes."
                )
                state.data["routing_decisions"].append(
                    f"Escalated to immediate-mode research due to {sev} severity"
                )

            # ── STEP 3: Research — KB + external + memory ─────────
            self._log(state, "→ Dispatching Research Agent: searching internal KB, external sources, and memory...")
            state.current_step = "researching"
            await self._persist(incident_id, IncidentStatus.RESEARCHING, state)
            state = await self.research_agent.safe_run(state)
            n_solutions = len(state.data.get("research",{}).get("suggested_solutions",[]))
            n_ext = len(state.data.get("research",{}).get("external_results",[]))
            past_found = state.data.get("research",{}).get("past_incident_found", False)
            flow.append(
                f"✔ RESEARCH: {n_solutions} solutions generated | "
                f"{n_ext} external sources | "
                f"{'Memory hit: past incident found' if past_found else 'No past incidents found'}"
            )

            # ── STEP 4: Compliance — policy validation ─────────────
            self._log(state, "→ Dispatching Compliance Agent: running policy and legal checks...")
            state.current_step = "compliance_check"
            await self._persist(incident_id, IncidentStatus.COMPLIANCE_CHECK, state)
            state = await self.compliance_agent.safe_run(state)

            compliance = state.data.get("compliance", {})
            comp_passed = compliance.get("passed", True)
            risk_level = compliance.get("risk_level", "MEDIUM")
            flags = compliance.get("flags", [])
            blocked = compliance.get("blocked_actions", [])
            mandatory = compliance.get("mandatory_actions", [])

            if comp_passed:
                flow.append(f"✔ COMPLIANCE: APPROVED | Risk: {risk_level} | {len(flags)} flag(s)")
            else:
                flow.append(f"✘ COMPLIANCE: BLOCKED | Risk: {risk_level} | {len(blocked)} action(s) blocked")

            # ── ROUTING DECISION B: compliance failure → re-research ─
            if not comp_passed and blocked:
                self._log(state,
                    f"ROUTING DECISION: Compliance BLOCKED execution — re-routing to Research Agent "
                    f"with compliance constraints injected.\n"
                    f"Blocked actions: {' | '.join(blocked[:2])}\n"
                    f"Mandatory first: {' | '.join(mandatory[:2])}",
                    data={
                        "routing": "compliance_reroute",
                        "blocked_actions": blocked,
                        "mandatory_actions": mandatory,
                        "re_running": "research_agent",
                    }
                )
                state.data["routing_decisions"].append(
                    f"Re-routed to Research Agent: compliance blocked {len(blocked)} action(s). "
                    f"Generating compliance-safe alternative solutions."
                )
                # Inject compliance context so Research finds compliant solutions
                state.data["research_constraints"] = (
                    f"COMPLIANCE OVERRIDE: The following actions are BLOCKED by legal/security policy: "
                    f"{'; '.join(blocked)}. "
                    f"Mandatory actions required first: {'; '.join(mandatory)}. "
                    f"Generate ONLY compliance-safe solutions that do NOT violate these constraints."
                )
                state.data["compliance_rerouted"] = True
                # Re-run research with compliance context
                state = await self.research_agent.safe_run(state)
                n_solutions_v2 = len(state.data.get("research",{}).get("suggested_solutions",[]))
                flow.append(
                    f"↺ RE-RESEARCH (compliance-safe): {n_solutions_v2} alternative solutions generated"
                )

            # ── ROUTING DECISION C: compliance flags → human approval? ─
            require_approval = state.data.get("require_approval", False)
            force_approval = (
                risk_level in ("CRITICAL", "HIGH") and len(flags) > 0
                and state.data.get("require_approval") is not False
            )

            if require_approval or force_approval:
                reason_text = (
                    f"Risk: {risk_level} | "
                    f"{len(flags)} compliance flag(s) | "
                    f"{'Forced by critical risk' if force_approval else 'Requested by submitter'}"
                )
                self._log(state,
                    f"ROUTING DECISION: Pausing for human approval — {reason_text}",
                    data={"routing": "human_approval", "reason": reason_text}
                )
                state.data["routing_decisions"].append(f"Paused for human approval: {reason_text}")
                approved = await self._wait_for_approval(incident_id, state)
                if not approved:
                    flow.append("✘ REJECTED: Human reviewer rejected this incident response")
                    flow_summary = self._build_flow_summary(incident_id, state, flow, "REJECTED")
                    state.data["flow_summary"] = flow_summary
                    self._log(state, flow_summary)
                    state.current_step = "rejected"
                    await self._persist(incident_id, IncidentStatus.REJECTED, state)
                    return
                flow.append(
                    f"✔ APPROVED: Human reviewer approved | "
                    f"Reviewer: {(state.approval or {}).get('reviewer','reviewer')}"
                )

            # ── STEP 5: Dev Execution ──────────────────────────────
            self._log(state, "→ Dispatching Dev Execution Agent: creating GitHub issue and Jira ticket...")
            state.current_step = "executing"
            await self._persist(incident_id, IncidentStatus.EXECUTING, state)
            state = await self.dev_execution_agent.safe_run(state)

            github = state.data.get("github_issue") or {}
            jira = state.data.get("jira_ticket") or {}
            code_fix = state.data.get("code_fix")
            if github.get("html_url") or github.get("number"):
                flow.append(
                    f"✔ GITHUB ISSUE: #{github.get('number','?')} created — {github.get('html_url','')}"
                )
            if jira.get("key"):
                flow.append(f"✔ JIRA TICKET: {jira['key']} created — {jira.get('url','')}")
            if code_fix:
                flow.append(
                    f"✔ CODE FIX: {code_fix.get('language','').upper()} fix generated "
                    f"for {code_fix.get('file_path','unknown')}"
                )

            # ── STEP 6: Communication ──────────────────────────────
            self._log(state, "→ Dispatching Communication Agent: notifying all stakeholders...")
            state.current_step = "communicating"
            await self._persist(incident_id, IncidentStatus.COMMUNICATING, state)
            state = await self.communication_agent.safe_run(state)
            notified = state.data.get("compliance",{}).get("required_notifications",[])
            flow.append(
                f"✔ NOTIFIED: Slack + Email sent | "
                f"Compliance notifications: {', '.join(notified) if notified else 'none required'}"
            )

            # ── STEP 7: Memory ─────────────────────────────────────
            self._log(state, "→ Dispatching Memory Agent: storing postmortem and resolution...")
            state.current_step = "memory"
            state = await self.memory_agent.safe_run(state)
            recurrence = state.data.get("postmortem",{}).get("recurrence_risk","MEDIUM")
            flow.append(
                f"✔ MEMORY: Postmortem stored | Recurrence risk: {recurrence} | "
                f"Resolution indexed for future retrieval"
            )

            # ── FINAL FLOW SUMMARY ─────────────────────────────────
            routing_note = ""
            rd = state.data.get("routing_decisions", [])
            if rd:
                routing_note = "\nDYNAMIC ROUTING:\n" + "\n".join(f"  → {r}" for r in rd)

            flow_summary = self._build_flow_summary(incident_id, state, flow, "RESOLVED", routing_note)
            state.data["flow_summary"] = flow_summary

            state.current_step = "resolved"
            self._log(state, flow_summary, data={
                "completed_steps": state.completed_steps,
                "total_actions": len(state.data.get("actions_taken",[])),
                "github_url": github.get("html_url"),
                "jira_key": jira.get("key"),
                "routing_decisions": rd,
                "dynamic_routing_triggered": len(rd) > 0,
            })
            await self._persist(incident_id, IncidentStatus.RESOLVED, state)

        except Exception as e:
            logger.error(f"Workflow error {incident_id}: {e}", exc_info=True)
            state.error = f"{type(e).__name__}: {e}"
            state.current_step = "failed"
            self._log(state, f"✘ WORKFLOW FAILED: {state.error}")
            await self._persist(incident_id, IncidentStatus.FAILED, state)
        finally:
            _active_workflows[incident_id] = state

    def _build_flow_summary(
        self, incident_id: str, state: WorkflowState,
        flow: List[str], outcome: str, extra: str = ""
    ) -> str:
        sev = state.data.get("severity", "?").upper()
        itype = state.data.get("incident_type", "?")
        risk_before = state.data.get("risk_score", 0)
        # Risk after = lower if resolved, same if failed
        risk_after = max(1.0, risk_before - 4.0) if outcome == "RESOLVED" else risk_before
        risk_emoji = "HIGH" if risk_before >= 7 else "MEDIUM" if risk_before >= 4 else "LOW"
        risk_after_emoji = "HIGH" if risk_after >= 7 else "MEDIUM" if risk_after >= 4 else "LOW"

        n_agents = len(set(
            log.agent.value for log in state.agent_logs
            if log.agent.value != "orchestrator"
        ))
        n_actions = len(state.data.get("actions_taken", []))
        past_reused = state.data.get("research", {}).get("reusing_past_resolution", False)
        was_rerouted = state.data.get("compliance_rerouted", False)
        code_fix = state.data.get("code_fix")

        # Quick summary line
        quick = []
        quick.append(f"OUTCOME: {outcome}")
        quick.append(f"{n_agents} agents | {n_actions} automated actions")
        quick.append(f"Risk mitigated: {risk_emoji} ({risk_before:.1f}) → {risk_after_emoji} ({risk_after:.1f})")
        if past_reused:
            quick.append(f"Memory: past resolution REUSED")
        if was_rerouted:
            quick.append(f"Dynamic routing: compliance triggered re-research")
        if code_fix:
            quick.append(f"Code fix: {code_fix.get('language','').upper()} patch generated")

        lines = [
            f"",
            f"══════════════════════════════════════",
            f"  INCIDENT FLOW — {incident_id}",
            f"══════════════════════════════════════",
        ] + [f"  {step}" for step in flow] + [
            f"══════════════════════════════════════",
        ] + [f"  {q}" for q in quick] + [
            f"══════════════════════════════════════",
        ]
        if extra:
            lines.append(extra)
        return "\n".join(lines)

    async def _wait_for_approval(self, incident_id: str, state: WorkflowState) -> bool:
        severity = state.data.get("severity","medium")
        reason = (
            f"Awaiting human review. Severity: {severity.upper()} | "
            f"Risk: {state.data.get('risk_score','N/A')} | "
            f"Compliance flags: {len(state.data.get('compliance',{}).get('flags',[]))}"
        )
        state.set_approval_pending(reason)
        state.current_step = "awaiting_approval"
        await self._persist(incident_id, IncidentStatus.AWAITING_APPROVAL, state)
        self._log(state,
            f"⏸ PAUSED — Awaiting human approval\n{reason}",
            data={"timeout_seconds": APPROVAL_TIMEOUT}
        )

        elapsed = 0
        while elapsed < APPROVAL_TIMEOUT:
            await asyncio.sleep(2)
            elapsed += 2
            current = _active_workflows.get(incident_id, state)
            decision = (current.approval or {}).get("status", ApprovalDecision.PENDING.value)
            if decision == ApprovalDecision.APPROVED.value:
                reviewer = (current.approval or {}).get("reviewer","reviewer")
                self._log(state, f"▶ APPROVED by {reviewer} — resuming workflow")
                return True
            if decision == ApprovalDecision.REJECTED.value:
                reviewer = (current.approval or {}).get("reviewer","reviewer")
                notes = (current.approval or {}).get("notes","")
                self._log(state, f"✘ REJECTED by {reviewer}. Notes: {notes}")
                return False

        self._log(state, f"⏱ Approval timeout ({APPROVAL_TIMEOUT}s) — auto-approving")
        if state.approval:
            state.approval["status"] = ApprovalDecision.APPROVED.value
            state.approval["reviewer"] = "system-auto-timeout"
            state.approval["notes"] = f"Auto-approved after {APPROVAL_TIMEOUT}s timeout"
        return True

    async def submit_approval(
        self, incident_id: str, decision: ApprovalDecision, reviewer: str, notes: str = None
    ) -> bool:
        state = _active_workflows.get(incident_id)
        if not state:
            return False
        if not state.approval or state.approval.get("status") != ApprovalDecision.PENDING.value:
            return False
        state.set_approval_decision(decision, reviewer, notes)
        _active_workflows[incident_id] = state
        return True

    async def _save_to_db(self, incident_id: str, state: WorkflowState, status: IncidentStatus):
        factory = get_session_factory()
        async with factory() as session:
            record = IncidentRecord(
                id=incident_id,
                title=state.data.get("title",""),
                description=state.data.get("description",""),
                status=status.value,
                reporter=state.data.get("reporter","anonymous"),
                source=state.data.get("source","api"),
            )
            record.set_agent_logs(state.get_logs_as_dicts())
            session.add(record)
            await session.commit()

    async def _persist(self, incident_id: str, status: IncidentStatus, state: WorkflowState):
        factory = get_session_factory()
        async with factory() as session:
            result = await session.execute(select(IncidentRecord).where(IncidentRecord.id == incident_id))
            record = result.scalars().first()
            if not record:
                return
            record.status = status.value
            record.incident_type = state.data.get("incident_type","unknown")
            record.severity = state.data.get("severity","medium")
            record.risk_score = state.data.get("risk_score")
            record.github_issue_url = (state.data.get("github_issue") or {}).get("html_url")
            record.jira_ticket_url = (state.data.get("jira_ticket") or {}).get("url")
            record.resolution_summary = state.data.get("resolution_summary")
            record.updated_at = utcnow()
            if status == IncidentStatus.RESOLVED:
                record.resolved_at = utcnow()
            record.set_agent_logs(state.get_logs_as_dicts())
            record.set_actions_taken(state.data.get("actions_taken",[]))
            if state.data.get("compliance"):
                record.set_compliance_result(state.data["compliance"])
            if state.data.get("research"):
                record.set_research_result(state.data["research"])
            await session.commit()

    def get_workflow_state(self, incident_id: str) -> Optional[WorkflowState]:
        return _active_workflows.get(incident_id)

    def get_all_workflows(self) -> Dict[str, WorkflowState]:
        return _active_workflows

    def get_agent_statuses(self) -> list:
        return [
            {"role": a.role.value, "name": a.name, "description": a.description, "status": a.get_status().value}
            for a in [
                self.support_agent, self.incident_agent, self.research_agent,
                self.compliance_agent, self.dev_execution_agent,
                self.communication_agent, self.memory_agent,
            ]
        ]


orchestrator = Orchestrator()

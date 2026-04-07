"""
AutoOps AI - Compliance Agent
POWERFUL: actively blocks unsafe actions, issues mandatory directives, scores risk.
"""

from core.models import AgentRole, AgentStatus, WorkflowState
from services.llm_client import llm_client
from agents.base_agent import BaseAgent


COMPLIANCE_POLICIES = """
AUTOOPS AI COMPLIANCE POLICIES (Non-negotiable):

SECURITY-01: Security incidents → CISO notification within 1 hour. No external disclosure before patch.
GDPR-01: User PII involved → DPO notification within 24h. Authority notification within 72h (Article 33).
PCI-DSS-01: Payment card data → immediate isolation + QSA notification. NEVER include card data in tickets.
ESCALATION-01: Critical severity → VP Engineering notification before public communications.
DATA-01: No customer PII in GitHub issues, Jira tickets, or Slack messages.
DEPLOY-01: Hotfixes require minimum 1 code review approval before production deployment.
AUDIT-01: All actions logged with actor, timestamp, and justification.
VENDOR-01: External vendor notifications require Legal team approval.
"""


class ComplianceAgent(BaseAgent):
    role = AgentRole.COMPLIANCE
    name = "Compliance Agent"
    description = "Enforces security, legal, and policy rules — can BLOCK actions and mandate notifications"

    SYSTEM_PROMPT = f"""You are the Compliance and Legal Officer Agent for AutoOps AI.
You have the AUTHORITY to BLOCK actions and mandate notifications. Be thorough and decisive.

{COMPLIANCE_POLICIES}

Analyze the incident and return a JSON object with EXACTLY these fields:
- passed: boolean (false = workflow execution BLOCKED)
- compliance_score: float 0.0-10.0
- risk_level: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" (your risk assessment)
- flags: list of compliance concerns with policy reference (e.g. "GDPR-01: User email data exposed")
- blocked_actions: list of specific actions that MUST NOT proceed (be explicit)
- mandatory_actions: list of required actions BEFORE proceeding (notifications, isolations, etc.)
- required_notifications: list of teams/roles to notify
- reasoning: 2-3 sentences explaining your compliance decision
- data_privacy_concerns: boolean
- requires_legal_review: boolean
- risk_score: float 0.0-10.0
- escalation_mandate: boolean — MUST escalate regardless of other factors

Be decisive. If in doubt, flag it. Safety over speed."""

    async def run(self, state: WorkflowState) -> WorkflowState:
        incident_type = state.data.get("incident_type", "unknown")
        severity = state.data.get("severity", "medium")
        title = state.data.get("extracted_title", state.data.get("title", ""))
        description = state.data.get("description", "")
        solutions = state.data.get("research", {}).get("suggested_solutions", [])
        affected = state.data.get("affected_components", [])
        business_impact = state.data.get("business_impact", "")

        self.log(state,
            f"COMPLIANCE SCAN: {incident_type.upper()} | {severity.upper()} severity\n"
            f"  Checking against GDPR, PCI-DSS, Security, and internal policies...")

        prompt = (
            f"Compliance review for this incident:\n\n"
            f"Title: {title}\n"
            f"Type: {incident_type} | Severity: {severity}\n"
            f"Description: {description[:1000]}\n"
            f"Affected components: {', '.join(affected) or 'unknown'}\n"
            f"Business impact: {business_impact}\n"
            f"Proposed solutions:\n" + "\n".join(f"  - {s}" for s in solutions[:5])
        )

        result = await llm_client.complete_json(prompt, system=self.SYSTEM_PROMPT)

        if result:
            risk_score = max(0.0, min(10.0, float(result.get("risk_score", state.data.get("risk_score", 5.0)))))
            compliance = {
                "passed": result.get("passed", True),
                "compliance_score": float(result.get("compliance_score", 8.0)),
                "risk_level": result.get("risk_level", "MEDIUM"),
                "flags": result.get("flags", []),
                "blocked_actions": result.get("blocked_actions", []),
                "mandatory_actions": result.get("mandatory_actions", []),
                "required_notifications": result.get("required_notifications", []),
                "reasoning": result.get("reasoning", ""),
                "data_privacy_concerns": result.get("data_privacy_concerns", False),
                "requires_legal_review": result.get("requires_legal_review", False),
                "risk_score": risk_score,
                "escalation_mandate": result.get("escalation_mandate", severity == "critical"),
            }
        else:
            # Rule-based fallback — still makes explicit decisions
            desc_lower = (title + " " + description).lower()
            has_pii = any(kw in desc_lower for kw in ["user data","email","password","personal","pii","account","gdpr"])
            is_payment = any(kw in desc_lower for kw in ["payment","credit card","billing","stripe","card","checkout"])
            is_security = incident_type == "security"
            is_breach = any(kw in desc_lower for kw in ["breach","unauthorized","compromised","leaked","exposed"])

            flags, blocked, mandatory, notifications = [], [], [], []
            risk_level = "LOW"

            if is_security or is_breach:
                flags.append("SECURITY-01: Security incident — CISO escalation required within 1 hour")
                mandatory.append("Isolate affected systems immediately")
                mandatory.append("Notify CISO via PagerDuty")
                notifications.append("CISO")
                blocked.append("Do not share vulnerability details externally")
                risk_level = "CRITICAL"
            if has_pii:
                flags.append("GDPR-01: Potential PII exposure — DPO notification required within 24 hours")
                mandatory.append("Notify DPO immediately")
                notifications.append("DPO")
                blocked.append("Do not include user data in GitHub issues or Jira tickets")
                risk_level = max(risk_level, "HIGH") if risk_level == "LOW" else risk_level
            if is_payment:
                flags.append("PCI-DSS-01: Payment data involved — immediate isolation and QSA notification")
                mandatory.append("Isolate payment service")
                mandatory.append("Notify Security Team and QSA")
                notifications.append("Security Team")
                blocked.append("Do not include card data in any tickets or logs")
                risk_level = "CRITICAL"
            if severity == "critical":
                flags.append("ESCALATION-01: Critical severity — VP Engineering notification before public communications")
                notifications.append("VP Engineering")
                if risk_level == "LOW": risk_level = "HIGH"

            risk_score_map = {"CRITICAL": 9.0, "HIGH": 7.0, "MEDIUM": 5.0, "LOW": 3.0}
            rs = risk_score_map.get(risk_level, 5.0)

            compliance = {
                "passed": len(blocked) == 0,
                "compliance_score": 5.0 if flags else 9.0,
                "risk_level": risk_level,
                "flags": flags,
                "blocked_actions": blocked,
                "mandatory_actions": mandatory,
                "required_notifications": list(set(notifications)),
                "reasoning": "Rule-based compliance check applied. " + (
                    f"Identified {len(flags)} policy violations requiring action." if flags
                    else "No policy violations detected."
                ),
                "data_privacy_concerns": has_pii,
                "requires_legal_review": has_pii or is_payment,
                "risk_score": rs,
                "escalation_mandate": severity == "critical" or is_security,
            }

        state.data["compliance"] = compliance
        state.data["risk_score"] = compliance["risk_score"]

        # Build detailed decision log
        status_verdict = "PASSED" if compliance["passed"] else "BLOCKED"
        risk_level = compliance["risk_level"]

        mandatory_str = ""
        if compliance["mandatory_actions"]:
            mandatory_str = "\nMANDATORY ACTIONS: " + " | ".join(compliance["mandatory_actions"][:3])

        blocked_str = ""
        if compliance["blocked_actions"]:
            blocked_str = "\nBLOCKED: " + " | ".join(compliance["blocked_actions"][:2])

        self.log(
            state,
            f"[Compliance Agent] Verdict: {status_verdict}\n"
            f"  Risk Level: {risk_level}\n"
            f"  Reason: {compliance['reasoning']}\n"
            f"  Score: {compliance['compliance_score']:.1f}/10 | Flags: {len(compliance['flags'])}\n"
            f"  Action: {'EXECUTION BLOCKED — mandatory remediation required' if not compliance['passed'] else 'APPROVED — proceed with execution'}"
            f"{mandatory_str}{blocked_str}",
            AgentStatus.COMPLETED,
            data={
                "verdict": status_verdict,
                "risk_level": risk_level,
                "score": compliance["compliance_score"],
                "flags": compliance["flags"],
                "blocked_actions": compliance["blocked_actions"],
                "mandatory_actions": compliance["mandatory_actions"],
                "required_notifications": compliance["required_notifications"],
                "reasoning": compliance["reasoning"],
                "risk_score": compliance["risk_score"],
                "data_privacy_concerns": compliance["data_privacy_concerns"],
                "escalation_mandate": compliance["escalation_mandate"],
            },
        )

        state.completed_steps.append("compliance_check")
        return state

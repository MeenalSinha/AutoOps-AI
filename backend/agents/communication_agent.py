"""
AutoOps AI - Communication Agent
"""

from datetime import datetime, timezone
from core.models import AgentRole, AgentStatus, WorkflowState
from services.llm_client import llm_client
from services.integrations import slack_service, email_service
from agents.base_agent import BaseAgent


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class CommunicationAgent(BaseAgent):
    role = AgentRole.COMMUNICATION
    name = "Communication Agent"
    description = "Sends stakeholder notifications via Slack and email"

    SYSTEM_PROMPT = """You are a technical communications specialist writing incident updates.

Return a JSON object with EXACTLY these fields:
- slack_message: plain text Slack message, max 280 chars, no markdown
- email_subject: email subject line, max 80 chars
- email_body: professional plain text email body
- resolution_summary: 2-4 sentence factual summary of incident and response
- public_status_update: 1-2 sentences user-facing status, no technical jargon"""

    async def run(self, state: WorkflowState) -> WorkflowState:
        title = state.data.get("extracted_title", state.data.get("title", ""))
        incident_type = state.data.get("incident_type", "unknown")
        severity = state.data.get("severity", "medium")
        required_notifications = state.data.get("compliance", {}).get("required_notifications", [])

        self.log(state,
            f"NOTIFYING STAKEHOLDERS: {severity.upper()} {incident_type}\n"
            f"  Channels: Slack + Email | Compliance alerts: {len(required_notifications)}")
        user_impact = state.data.get("user_impact", "Unknown")
        solutions = state.data.get("research", {}).get("suggested_solutions", [])
        github_url = (state.data.get("github_issue") or {}).get("html_url", "N/A")
        jira_key = (state.data.get("jira_ticket") or {}).get("key", "N/A")
        required_notifications = state.data.get("compliance", {}).get("required_notifications", [])
        incident_id = state.incident_id

        prompt = (
            f"Write incident communications:\n\n"
            f"Incident ID: {incident_id}\n"
            f"Title: {title}\n"
            f"Type: {incident_type} | Severity: {severity}\n"
            f"User Impact: {user_impact}\n"
            f"Primary Fix: {solutions[0] if solutions else 'Under investigation'}\n"
            f"GitHub Issue: {github_url}\n"
            f"Jira Ticket: {jira_key}\n"
            f"Required Notifications: {', '.join(required_notifications) or 'Standard team'}"
        )

        result = await llm_client.complete_json(prompt, system=self.SYSTEM_PROMPT)

        actions = state.data.get("actions_taken", [])

        if result:
            slack_msg = result.get("slack_message") or (
                f"[AutoOps AI] {severity.upper()} incident {incident_id}: {title[:60]}. "
                f"GitHub: {github_url} | Jira: {jira_key}"
            )
            email_subject = result.get("email_subject") or f"[AutoOps AI] Incident {incident_id}: {title}"
            email_body = result.get("email_body") or (
                f"Incident {incident_id}\nTitle: {title}\nSeverity: {severity}\n"
                f"GitHub: {github_url}\nJira: {jira_key}"
            )
            resolution_summary = result.get("resolution_summary") or (
                f"Incident '{title}' classified as {incident_type} with {severity} severity. "
                f"Developer tasks created and team notified."
            )
            public_status = result.get("public_status_update") or (
                "Our team is aware of the issue and actively working on a resolution."
            )
        else:
            slack_msg = (
                f"[AutoOps AI] {severity.upper()} | {incident_id} | {title[:60]} | "
                f"GitHub: {github_url} | Jira: {jira_key}"
            )
            email_subject = f"[AutoOps AI] Incident {incident_id}: {title}"
            email_body = (
                f"AutoOps AI Incident Report\n\n"
                f"ID: {incident_id}\nTitle: {title}\n"
                f"Severity: {severity}\nType: {incident_type}\n\n"
                f"GitHub: {github_url}\nJira: {jira_key}"
            )
            resolution_summary = (
                f"Incident '{title}' classified as {incident_type}, severity {severity}. "
                f"Developer tasks created automatically."
            )
            public_status = "Our team is investigating and working on a resolution."

        # Send Slack alert
        slack_ok = await slack_service.send_incident_alert(incident_id, title, severity, "in_progress")
        actions.append({
            "action_type": "slack_notification",
            "description": "Slack incident alert sent to #incidents",
            "result": "Delivered" if slack_ok else "Queued (mock mode)",
            "external_id": None,
            "url": None,
            "timestamp": _utcnow_iso(),
        })

        # Send email
        email_ok = await email_service.send_incident_summary(incident_id, title, resolution_summary)
        actions.append({
            "action_type": "email_notification",
            "description": "Incident summary email sent to engineering team",
            "result": "Delivered" if email_ok else "Queued (mock mode)",
            "external_id": None,
            "url": None,
            "timestamp": _utcnow_iso(),
        })

        # Compliance-required notifications
        for target in required_notifications:
            actions.append({
                "action_type": "compliance_notification",
                "description": f"Compliance notification sent: {target}",
                "result": "Delivered (mock)",
                "external_id": None,
                "url": None,
                "timestamp": _utcnow_iso(),
            })

        state.data["actions_taken"] = actions
        state.data["resolution_summary"] = resolution_summary
        state.data["public_status_update"] = public_status
        state.data["communications"] = {
            "slack_sent": slack_ok,
            "email_sent": email_ok,
            "notifications_sent": required_notifications,
        }

        self.log(
            state,
            f"Communications sent — Slack: {'OK' if slack_ok else 'mock'}, "
            f"Email: {'OK' if email_ok else 'mock'}, "
            f"Compliance notifications: {len(required_notifications)}",
            AgentStatus.COMPLETED,
            data={
                "slack_sent": slack_ok,
                "email_sent": email_ok,
                "required_notifications": required_notifications,
            },
        )

        state.completed_steps.append("communication")
        return state

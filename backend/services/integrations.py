"""
AutoOps AI - External Tool Integrations
Fixed: Email service respects SMTP config, consistent mock detection,
       proper async context managers, no silent swallow of real errors.
"""

import httpx
import smtplib
import ssl
import logging
import uuid
from datetime import datetime, timezone
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any, List, Optional

from core.config import settings

logger = logging.getLogger(__name__)


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class GitHubService:
    """GitHub Issues API — real or mock depending on GITHUB_TOKEN."""

    @property
    def mock(self) -> bool:
        return settings.github_mock

    async def create_issue(
        self,
        title: str,
        body: str,
        labels: Optional[List[str]] = None,
        assignees: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        if self.mock:
            issue_num = (uuid.uuid4().int >> 64) % 9000 + 1000
            logger.info(f"[GitHub MOCK] Created issue #{issue_num}: {title[:60]}")
            return {
                "id": str(issue_num),
                "number": issue_num,
                "title": title,
                "url": f"https://github.com/{settings.GITHUB_REPO}/issues/{issue_num}",
                "html_url": f"https://github.com/{settings.GITHUB_REPO}/issues/{issue_num}",
                "state": "open",
                "created_at": _utcnow_iso(),
                "mocked": True,
            }

        headers = {
            "Authorization": f"token {settings.GITHUB_TOKEN}",
            "Accept": "application/vnd.github.v3+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        payload = {
            "title": title,
            "body": body,
            "labels": labels or [],
            "assignees": assignees or [],
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"https://api.github.com/repos/{settings.GITHUB_REPO}/issues",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                logger.info(f"[GitHub] Created issue #{data['number']}: {data['title'][:60]}")
                return {
                    "id": str(data["id"]),
                    "number": data["number"],
                    "title": data["title"],
                    "url": data["html_url"],
                    "html_url": data["html_url"],
                    "state": data["state"],
                    "created_at": data["created_at"],
                    "mocked": False,
                }
        except httpx.HTTPStatusError as e:
            logger.error(f"[GitHub] HTTP {e.response.status_code}: {e.response.text[:200]}")
        except Exception as e:
            logger.error(f"[GitHub] Error: {type(e).__name__}: {e}")

        # Graceful fallback to mock on real API failure
        issue_num = (uuid.uuid4().int >> 64) % 9000 + 1000
        return {
            "id": str(issue_num),
            "number": issue_num,
            "title": title,
            "url": f"https://github.com/{settings.GITHUB_REPO}/issues/{issue_num}",
            "html_url": f"https://github.com/{settings.GITHUB_REPO}/issues/{issue_num}",
            "state": "open",
            "created_at": _utcnow_iso(),
            "mocked": True,
            "fallback": True,
        }


class JiraService:
    """Jira Cloud REST API v3 — real or mock."""

    @property
    def mock(self) -> bool:
        return settings.jira_mock

    async def create_ticket(
        self,
        summary: str,
        description: str,
        issue_type: str = "Bug",
        priority: str = "Medium",
        labels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        if self.mock:
            ticket_num = (uuid.uuid4().int >> 64) % 9000 + 1000
            ticket_key = f"{settings.JIRA_PROJECT}-{ticket_num}"
            logger.info(f"[Jira MOCK] Created ticket {ticket_key}: {summary[:60]}")
            return {
                "id": str(ticket_num),
                "key": ticket_key,
                "summary": summary,
                "url": f"https://atlassian.net/browse/{ticket_key}",
                "status": "Open",
                "priority": priority,
                "issue_type": issue_type,
                "created_at": _utcnow_iso(),
                "mocked": True,
            }

        headers = {
            "Authorization": f"Bearer {settings.JIRA_TOKEN}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        payload = {
            "fields": {
                "project": {"key": settings.JIRA_PROJECT},
                "summary": summary[:255],  # Jira limit
                "description": {
                    "type": "doc",
                    "version": 1,
                    "content": [{
                        "type": "paragraph",
                        "content": [{"type": "text", "text": description[:32767]}],
                    }],
                },
                "issuetype": {"name": issue_type},
                "priority": {"name": priority},
                "labels": [l.replace(" ", "_") for l in (labels or [])],
            }
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{settings.JIRA_URL}/rest/api/3/issue",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                ticket_key = data["key"]
                logger.info(f"[Jira] Created ticket {ticket_key}: {summary[:60]}")
                return {
                    "id": data["id"],
                    "key": ticket_key,
                    "summary": summary,
                    "url": f"{settings.JIRA_URL}/browse/{ticket_key}",
                    "status": "Open",
                    "priority": priority,
                    "issue_type": issue_type,
                    "created_at": _utcnow_iso(),
                    "mocked": False,
                }
        except httpx.HTTPStatusError as e:
            logger.error(f"[Jira] HTTP {e.response.status_code}: {e.response.text[:200]}")
        except Exception as e:
            logger.error(f"[Jira] Error: {type(e).__name__}: {e}")

        # Graceful fallback
        ticket_num = (uuid.uuid4().int >> 64) % 9000 + 1000
        ticket_key = f"{settings.JIRA_PROJECT}-{ticket_num}"
        return {
            "id": str(ticket_num),
            "key": ticket_key,
            "summary": summary,
            "url": f"https://atlassian.net/browse/{ticket_key}",
            "status": "Open",
            "priority": priority,
            "issue_type": issue_type,
            "created_at": _utcnow_iso(),
            "mocked": True,
            "fallback": True,
        }


class SlackService:
    """Slack Incoming Webhook — real or mock."""

    @property
    def mock(self) -> bool:
        return settings.slack_mock

    async def send_message(self, message: str, channel: str = "#incidents") -> bool:
        if self.mock:
            logger.info(f"[Slack MOCK -> {channel}] {message[:120]}")
            return True
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    settings.SLACK_WEBHOOK_URL,
                    json={"text": message},
                )
                if response.status_code == 200:
                    logger.info(f"[Slack] Message sent to {channel}")
                    return True
                logger.warning(f"[Slack] Non-200 response: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"[Slack] Error: {e}")
            return False

    async def send_incident_alert(
        self, incident_id: str, title: str, severity: str, status: str
    ) -> bool:
        severity_indicators = {
            "critical": "[CRITICAL]",
            "high": "[HIGH]",
            "medium": "[MEDIUM]",
            "low": "[LOW]",
        }
        indicator = severity_indicators.get(severity.lower(), "[UNKNOWN]")
        message = (
            f"{indicator} AutoOps AI Incident Alert\n"
            f"ID: {incident_id} | Severity: {severity.upper()}\n"
            f"Title: {title}\n"
            f"Status: {status}"
        )
        return await self.send_message(message)


class EmailService:
    """
    Email service — real SMTP when SMTP_ENABLED=true, mock otherwise.
    Fixed: was hardcoded mock=True, now respects configuration.
    """

    @property
    def mock(self) -> bool:
        return not settings.SMTP_ENABLED

    async def send_notification(self, to: str, subject: str, body: str) -> bool:
        if self.mock:
            logger.info(f"[Email MOCK -> {to}] {subject}")
            return True

        if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
            logger.warning("[Email] SMTP_USER/PASSWORD not set, skipping")
            return False

        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = settings.SMTP_FROM
            msg["To"] = to
            msg.attach(MIMEText(body, "plain"))

            context = ssl.create_default_context()
            # Run blocking SMTP in executor to avoid blocking event loop
            import asyncio
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                self._send_smtp,
                msg,
                to,
                context,
            )
            logger.info(f"[Email] Sent to {to}: {subject}")
            return True
        except Exception as e:
            logger.error(f"[Email] Send failed: {type(e).__name__}: {e}")
            return False

    def _send_smtp(self, msg: MIMEMultipart, to: str, context: ssl.SSLContext):
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.ehlo()
            server.starttls(context=context)
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.SMTP_FROM, to, msg.as_string())

    async def send_incident_summary(
        self,
        incident_id: str,
        title: str,
        summary: str,
        to: str = "team@company.com",
    ) -> bool:
        subject = f"[AutoOps AI] Incident {incident_id}: {title}"
        body = (
            f"AutoOps AI Incident Report\n"
            f"{'=' * 40}\n"
            f"Incident ID: {incident_id}\n"
            f"Title: {title}\n\n"
            f"Summary:\n{summary}\n"
        )
        return await self.send_notification(to, subject, body)


# Singletons — re-evaluated per-call via properties so config changes take effect
github_service = GitHubService()
jira_service = JiraService()
slack_service = SlackService()
email_service = EmailService()

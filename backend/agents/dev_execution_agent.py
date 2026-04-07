"""
AutoOps AI - Dev Execution Agent
Creates GitHub Issues, Jira tickets, AND generates real code fix suggestions.
"""

from datetime import datetime, timezone
from core.models import AgentRole, AgentStatus, WorkflowState
from services.llm_client import llm_client
from services.integrations import github_service, jira_service
from agents.base_agent import BaseAgent


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


SEVERITY_TO_PRIORITY = {"critical": "Highest", "high": "High", "medium": "Medium", "low": "Low"}
TYPE_TO_JIRA = {"bug": "Bug", "outage": "Bug", "feature": "Story",
                "compliance_risk": "Task", "performance": "Bug", "security": "Task", "unknown": "Task"}

CODE_FIX_SYSTEM = """You are a senior software engineer generating a specific code fix suggestion for an incident.
Return a JSON with:
- language: programming language (python, javascript, sql, bash, yaml, etc.)
- fix_description: what this code does to fix the issue (1-2 sentences)
- code: the actual fix code snippet (realistic, not pseudocode — make it production-quality)
- file_path: suggested file path where this change would go (e.g. "services/payment/webhook.py")
- test_command: command to verify the fix works

Generate a REAL, SPECIFIC code fix based on the incident details. Not generic boilerplate."""


class DevExecutionAgent(BaseAgent):
    role = AgentRole.DEV_EXECUTION
    name = "Dev Execution Agent"
    description = "Creates GitHub issues, Jira tickets, and generates code fix suggestions"

    SYSTEM_PROMPT = """You are the Dev Execution Agent for AutoOps AI.
Your job is to create detailed, actionable developer tasks and suggest code fixes.

Return a JSON with:
- github_title: clear title max 72 chars, format: "[SEVERITY] Brief description"
- github_body: full GitHub Markdown (## Summary, ## Root Cause, ## Reproduction Steps, ## Proposed Fix, ## Acceptance Criteria)
- jira_summary: concise summary max 100 chars
- jira_description: plain text with full context
- jira_issue_type: Bug | Task | Story | Epic
- jira_priority: Lowest | Low | Medium | High | Highest
- labels: list max 5 items, lowercase-hyphenated
- acceptance_criteria: list of specific criteria to consider resolved
- needs_code_fix: boolean — does this need a code change?"""

    async def run(self, state: WorkflowState) -> WorkflowState:
        compliance = state.data.get("compliance", {})

        # Hard compliance block
        if not compliance.get("passed", True) and compliance.get("blocked_actions"):
            blocked = compliance["blocked_actions"]
            self.log(
                state,
                f"EXECUTION BLOCKED by Compliance Agent.\n"
                f"Blocked actions: {' | '.join(blocked[:3])}\n"
                f"Mandatory actions required first: {' | '.join((compliance.get('mandatory_actions') or [])[:2])}",
                AgentStatus.FAILED,
                data={"blocked_by": "compliance", "blocked_actions": blocked},
            )
            state.data.update({"github_issue": None, "jira_ticket": None, "code_fix": None})
            state.completed_steps.append("dev_execution")
            return state

        title = state.data.get("extracted_title", state.data.get("title", ""))
        description = state.data.get("description", "")
        incident_type = state.data.get("incident_type", "bug")
        severity = state.data.get("severity", "medium")
        solutions = state.data.get("research", {}).get("suggested_solutions", [])
        root_cause = state.data.get("research", {}).get("root_cause_hypothesis", "Unknown")
        immediate_action = state.data.get("research", {}).get("recommended_immediate_action", "")
        business_impact = state.data.get("business_impact", "")
        affected = state.data.get("affected_components", [])
        labels = state.data.get("suggested_labels", [severity, incident_type])

        jira_priority = SEVERITY_TO_PRIORITY.get(severity, "Medium")
        jira_type = TYPE_TO_JIRA.get(incident_type, "Bug")

        self.log(state,
            f"CREATING DEVELOPER TASKS: {incident_type.upper()} | Priority: {jira_priority}\n"
            f"  GitHub Issue + Jira Ticket + Code Fix...")

        prompt = (
            f"Create detailed developer tasks for this incident:\n\n"
            f"Title: {title}\nType: {incident_type} | Severity: {severity}\n"
            f"Description: {description[:600]}\n"
            f"Root Cause: {root_cause}\n"
            f"Immediate Action: {immediate_action}\n"
            f"Business Impact: {business_impact}\n"
            f"Affected Components: {', '.join(affected) or 'unknown'}\n"
            f"Solutions:\n" + "\n".join(f"  {i+1}. {s}" for i,s in enumerate(solutions[:5]))
        )

        result = await llm_client.complete_json(prompt, system=self.SYSTEM_PROMPT)

        if result:
            github_title = (result.get("github_title") or f"[{severity.upper()}] {title}")[:72]
            github_body = result.get("github_body") or self._default_body(title, description, root_cause, solutions, business_impact)
            jira_summary = (result.get("jira_summary") or title)[:100]
            jira_desc = result.get("jira_description") or f"{description}\n\nRoot cause: {root_cause}"
            jira_type_final = result.get("jira_issue_type", jira_type)
            jira_priority_final = result.get("jira_priority", jira_priority)
            task_labels = result.get("labels", labels)
            acceptance_criteria = result.get("acceptance_criteria", [])
            needs_code_fix = result.get("needs_code_fix", True)
        else:
            github_title = f"[{severity.upper()}] {title}"[:72]
            github_body = self._default_body(title, description, root_cause, solutions, business_impact)
            jira_summary = title[:100]
            jira_desc = f"{description}\n\nRoot cause: {root_cause}\nBusiness impact: {business_impact}"
            jira_type_final, jira_priority_final = jira_type, jira_priority
            task_labels, acceptance_criteria = labels, []
            needs_code_fix = incident_type in ("bug", "outage", "performance")

        actions = state.data.get("actions_taken", [])

        # Generate code fix suggestion if applicable
        code_fix = None
        if needs_code_fix:
            self.log(state, "Generating code fix suggestion...")
            fix_prompt = (
                f"Generate a specific code fix for:\n"
                f"Title: {title}\nType: {incident_type}\nSeverity: {severity}\n"
                f"Root Cause: {root_cause}\nAffected: {', '.join(affected[:3]) or 'unknown'}\n"
                f"Immediate action needed: {immediate_action}\n"
                f"Solutions: {'; '.join(solutions[:3])}"
            )
            fix_result = await llm_client.complete_json(fix_prompt, system=CODE_FIX_SYSTEM)
            if fix_result and fix_result.get("code"):
                code_fix = fix_result
                self.log(state,
                    f"[Dev Agent] Auto-generated code fix:\n"
                    f"  Language: {fix_result.get('language','unknown').upper()}\n"
                    f"  File: {fix_result.get('file_path','unknown')}\n"
                    f"  Fix: {fix_result.get('fix_description','')}\n"
                    f"  Test: {fix_result.get('test_command','')}\n"
                    f"  Code preview: {str(fix_result.get('code',''))[:120]}...",
                    data={
                        "language": fix_result.get("language"),
                        "file_path": fix_result.get("file_path"),
                        "fix_description": fix_result.get("fix_description"),
                        "test_command": fix_result.get("test_command"),
                        "code_preview": str(fix_result.get("code",""))[:200],
                    }
                )

        # Create GitHub Issue
        self.log(state, f"Creating GitHub Issue: \"{github_title}\"...")
        github_result = await github_service.create_issue(
            title=github_title, body=github_body,
            labels=[str(l).lower().replace(" ","-") for l in task_labels[:5]],
        )
        state.data["github_issue"] = github_result
        state.data["code_fix"] = code_fix
        state.data["acceptance_criteria"] = acceptance_criteria
        actions.append({
            "action_type": "github_issue",
            "description": f"GitHub Issue created: {github_title}",
            "result": f"Issue #{github_result.get('number')} {'(real)' if not github_result.get('mocked') else '(mock)'}",
            "external_id": github_result.get("id"),
            "url": github_result.get("html_url"),
            "timestamp": _utcnow_iso(),
        })

        # Create Jira Ticket
        self.log(state, f"Creating Jira ticket: \"{jira_summary}\" (Priority: {jira_priority_final})...")
        jira_result = await jira_service.create_ticket(
            summary=jira_summary, description=jira_desc,
            issue_type=jira_type_final, priority=jira_priority_final, labels=task_labels,
        )
        state.data["jira_ticket"] = jira_result
        actions.append({
            "action_type": "jira_ticket",
            "description": f"Jira ticket created: {jira_summary}",
            "result": f"Ticket {jira_result.get('key')} {'(real)' if not jira_result.get('mocked') else '(mock)'}",
            "external_id": jira_result.get("key"),
            "url": jira_result.get("url"),
            "timestamp": _utcnow_iso(),
        })
        state.data["actions_taken"] = actions

        code_fix_msg = f"\nCode fix generated: {code_fix.get('language','').upper()} — {code_fix.get('fix_description','')[:80]}" if code_fix else ""
        self.log(
            state,
            f"Developer tasks created successfully\n"
            f"GitHub Issue: #{github_result.get('number')} at {github_result.get('html_url')}\n"
            f"Jira Ticket: {jira_result.get('key')} at {jira_result.get('url')}"
            f"{code_fix_msg}",
            AgentStatus.COMPLETED,
            data={
                "github_number": github_result.get("number"),
                "github_url": github_result.get("html_url"),
                "jira_key": jira_result.get("key"),
                "jira_url": jira_result.get("url"),
                "code_fix_generated": code_fix is not None,
                "code_fix_language": code_fix.get("language") if code_fix else None,
            },
        )

        state.completed_steps.append("dev_execution")
        return state

    def _default_body(self, title, description, root_cause, solutions, business_impact):
        sol_md = "\n".join(f"- [ ] {s}" for s in solutions[:5]) or "- [ ] Manual investigation required"
        return (
            f"## Summary\n{description}\n\n"
            f"## Business Impact\n{business_impact}\n\n"
            f"## Root Cause Hypothesis\n{root_cause}\n\n"
            f"## Proposed Fix\n{sol_md}\n\n"
            f"## Acceptance Criteria\n- [ ] Issue fully resolved with no recurrence\n"
            f"- [ ] Monitoring confirms normal error rates\n- [ ] Postmortem completed\n\n"
            f"---\n*Created automatically by AutoOps AI*"
        )

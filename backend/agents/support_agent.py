"""
AutoOps AI - Support Agent
"""

from core.models import AgentRole, AgentStatus, WorkflowState
from services.llm_client import llm_client
from agents.base_agent import BaseAgent


class SupportAgent(BaseAgent):
    role = AgentRole.SUPPORT
    name = "Support Agent"
    description = "Ingests and structures raw incident input from any source"

    SYSTEM_PROMPT = """You are a technical support intake specialist. Extract structured data from incident reports.

Return a JSON object with EXACTLY these fields:
- extracted_title: clean concise title, max 80 chars
- extracted_summary: 2-3 sentence factual summary
- user_impact: specific description of who is affected and how
- urgency_signals: list of urgency indicators found (e.g. "production down", "data loss", "revenue impact")
- structured_data: dict of any technical details (error_codes, urls, timestamps, metrics, etc.)
- requires_immediate_action: boolean

Extract only what is explicitly stated. Do not infer."""

    async def run(self, state: WorkflowState) -> WorkflowState:
        self.log(state,
            f"INGESTING INCIDENT from '{state.data.get("source","api")}'\n"
            f"  Reporter: {state.data.get("reporter","anonymous")} | Extracting structured data...")

        prompt = (
            f"Process this incident report (source: {state.data.get('source', 'api')}):\n\n"
            f"Title: {state.data.get('title', '')}\n"
            f"Description: {state.data.get('description', '')}"
        )

        result = await llm_client.complete_json(prompt, system=self.SYSTEM_PROMPT)

        if result:
            state.data["extracted_title"] = result.get("extracted_title", state.data.get("title", ""))
            state.data["extracted_summary"] = result.get("extracted_summary", state.data.get("description", "")[:300])
            state.data["user_impact"] = result.get("user_impact", "Impact not determined")
            state.data["urgency_signals"] = result.get("urgency_signals", [])
            state.data["structured_technical_data"] = result.get("structured_data", {})
            state.data["requires_immediate_action"] = result.get("requires_immediate_action", False)

            self.log(
                state,
                f"Input structured. Urgency signals: {result.get('urgency_signals', ['none'])}. "
                f"Immediate action needed: {result.get('requires_immediate_action', False)}",
                AgentStatus.COMPLETED,
                data={
                    "extracted_title": result.get("extracted_title"),
                    "user_impact": result.get("user_impact"),
                    "urgency_signals": result.get("urgency_signals"),
                    "requires_immediate_action": result.get("requires_immediate_action"),
                },
            )
        else:
            state.data["extracted_title"] = state.data.get("title", "")
            state.data["extracted_summary"] = state.data.get("description", "")[:300]
            state.data["user_impact"] = "Unknown — LLM unavailable"
            state.data["urgency_signals"] = []
            state.data["structured_technical_data"] = {}
            state.data["requires_immediate_action"] = False
            self.log(state, "Input processed with defaults (LLM unavailable)", AgentStatus.COMPLETED)

        state.completed_steps.append("support_intake")
        return state

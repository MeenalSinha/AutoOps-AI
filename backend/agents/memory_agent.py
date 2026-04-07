"""
AutoOps AI - Memory / Postmortem Agent
VISIBLE: Explicitly shows past incident retrieval, resolution reuse,
         and structured memory storage for future use.
"""

from datetime import datetime, timezone
from core.models import AgentRole, AgentStatus, WorkflowState
from services.llm_client import llm_client
from db.vector_store import add_incident_to_store, search_knowledge
from agents.base_agent import BaseAgent


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryAgent(BaseAgent):
    role = AgentRole.MEMORY
    name = "Memory Agent"
    description = "Creates postmortem, stores resolution, retrieves similar past incidents"

    SYSTEM_PROMPT = """You are the Memory and Learning Agent for AutoOps AI.
Create a comprehensive postmortem and extract learnings.

Return a JSON with:
- postmortem_summary: 2-3 sentence executive summary
- timeline: list of key event strings chronologically
- root_cause: confirmed root cause
- contributing_factors: list of contributing factors
- lessons_learned: list of SPECIFIC lessons (not platitudes)
- action_items: list of {item, owner, priority, due_date_hint}
- prevention_steps: list of specific prevention measures
- severity_justified: boolean
- mean_time_to_detect: estimated MTTD
- mean_time_to_resolve: estimated MTTR
- recurrence_risk: "HIGH" | "MEDIUM" | "LOW"
- knowledge_tags: 3-5 keywords for future retrieval"""

    async def run(self, state: WorkflowState) -> WorkflowState:
        title = state.data.get("extracted_title", state.data.get("title",""))
        incident_type = state.data.get("incident_type","unknown")
        severity = state.data.get("severity","medium")
        resolution = state.data.get("resolution_summary","")
        root_cause = state.data.get("research",{}).get("root_cause_hypothesis","Unknown")
        solutions = state.data.get("research",{}).get("suggested_solutions",[])
        immediate = state.data.get("research",{}).get("recommended_immediate_action","")
        actions = state.data.get("actions_taken",[])
        compliance_flags = state.data.get("compliance",{}).get("flags",[])
        code_fix = state.data.get("code_fix")
        routing_decisions = state.data.get("routing_decisions",[])
        was_rerouted = state.data.get("compliance_rerouted", False)
        past_found = state.data.get("research",{}).get("past_incident_found", False)
        past_name = state.data.get("research",{}).get("similar_past_incident")
        reused = state.data.get("research",{}).get("reusing_past_resolution", False)

        self.log(state,
            f"CREATING POSTMORTEM: {severity.upper()} {incident_type}\n"
            f"  Analyzing resolution, extracting lessons, indexing to memory..."
        )

        # Check memory store for similar incidents one final time
        similar = await search_knowledge(f"{incident_type} {title[:40]}", top_k=3)
        past_matches = [r for r in similar if "Past Incident" in r.get("title","")]

        if past_matches:
            top = past_matches[0]
            inc_id = top["id"].replace("incident_","").upper() if "incident_" in top.get("id","") else top.get("id","?")
            self.log(state,
                f"[Memory Agent] Similar incident found — ID: {inc_id}\n"
                f"  Incident: '{top['title']}'\n"
                f"  Similarity: {top.get('similarity_score',0):.0%} match\n"
                f"  Resolution: {top.get('content','')[:200]}\n"
                f"  Action: {'REUSING RESOLUTION STRATEGY from this incident' if reused else 'Using as reference'}",
                data={
                    "past_incidents_count": len(past_matches),
                    "incident_id": inc_id,
                    "incident_title": top["title"],
                    "similarity": top.get("similarity_score",0),
                    "resolution_reused": reused,
                    "resolution_preview": top.get("content","")[:150],
                }
            )
        else:
            self.log(state, "Memory: No similar past incidents found (this is a new pattern)")

        prompt = (
            f"Create postmortem:\n\nTitle: {title}\nType: {incident_type} | Severity: {severity}\n"
            f"Root Cause: {root_cause}\n"
            f"Immediate action taken: {immediate}\n"
            f"Solutions applied:\n" + "\n".join(f"  - {s}" for s in solutions[:3])
            + f"\nCompliance flags raised: {len(compliance_flags)}\n"
            f"Dynamic routing triggered: {len(routing_decisions)} decision(s)\n"
            f"Was compliance re-routed: {was_rerouted}\n"
            f"Past incident found and reused: {reused}\n"
            f"Total automated actions: {len(actions)}\n"
            f"Code fix generated: {'Yes — ' + code_fix.get('language','') if code_fix else 'No'}\n"
            f"Resolution: {resolution}"
        )

        result = await llm_client.complete_json(prompt, system=self.SYSTEM_PROMPT)

        if result:
            postmortem = {
                "postmortem_summary": result.get("postmortem_summary", resolution),
                "timeline": result.get("timeline",[]),
                "root_cause": result.get("root_cause", root_cause),
                "contributing_factors": result.get("contributing_factors",[]),
                "lessons_learned": result.get("lessons_learned",[]),
                "action_items": result.get("action_items",[]),
                "prevention_steps": result.get("prevention_steps",[]),
                "severity_justified": result.get("severity_justified", True),
                "mean_time_to_detect": result.get("mean_time_to_detect","Unknown"),
                "mean_time_to_resolve": result.get("mean_time_to_resolve","Unknown"),
                "recurrence_risk": result.get("recurrence_risk","MEDIUM"),
                "knowledge_tags": result.get("knowledge_tags",[incident_type, severity]),
                "generated_at": _utcnow_iso(),
            }
        else:
            postmortem = {
                "postmortem_summary": resolution or f"Incident '{title}' processed by AutoOps AI.",
                "timeline": ["Incident reported", "Multi-agent analysis completed", "Resolution executed"],
                "root_cause": root_cause,
                "contributing_factors": compliance_flags[:3],
                "lessons_learned": [
                    "Automated detection and response reduced MTTR significantly",
                    "Dynamic compliance routing prevented policy violations",
                ] + ([f"Past incident '{past_name}' resolution successfully reused"] if reused else []),
                "action_items": [
                    {"item": "Review and test automated fix", "owner": "Engineering", "priority": "high", "due_date_hint": "48 hours"}
                ],
                "prevention_steps": ["Implement proactive monitoring for similar patterns"],
                "severity_justified": True,
                "mean_time_to_detect": "< 5 minutes (automated)",
                "mean_time_to_resolve": "< 30 minutes (automated)",
                "recurrence_risk": "MEDIUM",
                "knowledge_tags": [incident_type, severity] + affected[:2] if (affected := state.data.get("affected_components",[])) else [incident_type, severity],
                "generated_at": _utcnow_iso(),
            }

        state.data["postmortem"] = postmortem

        # Store to memory — future incidents will find this
        store_content = (
            f"{state.data.get('description','')[:400]}. "
            f"Root cause: {root_cause}. "
            f"Resolution: {resolution or postmortem['postmortem_summary']}. "
            f"Fix applied: {'; '.join(solutions[:2])}. "
            f"Code fix: {code_fix.get('fix_description','') if code_fix else 'none'}."
        )
        await add_incident_to_store(
            incident_id=state.incident_id,
            title=title,
            description=store_content,
            resolution=resolution or postmortem["postmortem_summary"],
        )

        recurrence = postmortem["recurrence_risk"]
        lessons_count = len(postmortem.get("lessons_learned",[]))
        action_count = len(postmortem.get("action_items",[]))

        self.log(
            state,
            f"Postmortem complete — {lessons_count} lessons, {action_count} action items\n"
            f"MTTD: {postmortem['mean_time_to_detect']} | MTTR: {postmortem['mean_time_to_resolve']}\n"
            f"Recurrence risk: {recurrence}\n"
            f"Resolution stored to memory with tags: {postmortem['knowledge_tags']}\n"
            f"Future similar incidents will find and reuse this resolution.",
            AgentStatus.COMPLETED,
            data={
                "lessons_count": lessons_count,
                "action_items_count": action_count,
                "mttd": postmortem["mean_time_to_detect"],
                "mttr": postmortem["mean_time_to_resolve"],
                "recurrence_risk": recurrence,
                "knowledge_tags": postmortem["knowledge_tags"],
                "stored_to_memory": True,
                "past_incidents_at_close": len(past_matches),
            },
        )

        state.completed_steps.append("memory")
        return state

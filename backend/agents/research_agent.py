"""
AutoOps AI - Research Agent
INTELLIGENT: Checks memory FIRST, injects past resolutions into LLM context,
             applies compliance constraints when re-routed, shows memory reuse.
"""

from core.models import AgentRole, AgentStatus, WorkflowState
from services.llm_client import llm_client
from services.web_search import search_external
from db.vector_store import search_knowledge
from agents.base_agent import BaseAgent


class ResearchAgent(BaseAgent):
    role = AgentRole.RESEARCH
    name = "Research Agent"
    description = "Searches KB + external sources + memory. Retrieves past resolutions for reuse."

    SYSTEM_PROMPT = """You are the Research Agent for AutoOps AI.
You have searched the knowledge base, external sources, and memory. Make SPECIFIC, actionable recommendations.

Return a JSON object with EXACTLY these fields:
- solutions: list of SPECIFIC actionable steps ordered by priority (include commands/URLs where possible)
- root_cause_hypothesis: specific technical root cause with evidence from sources
- estimated_resolution_time: realistic time estimate (e.g. "15-30 minutes")
- requires_escalation: boolean
- escalation_reason: specific reason or empty string
- confidence: float 0.0-1.0
- references: list of source titles used
- similar_past_incident: description of the most similar past incident (or null)
- recommended_immediate_action: SINGLE most important action to take RIGHT NOW
- reusing_past_resolution: boolean — true if applying a solution from a past incident"""

    async def run(self, state: WorkflowState) -> WorkflowState:
        title = state.data.get("extracted_title", state.data.get("title",""))
        description = state.data.get("description","")
        incident_type = state.data.get("incident_type","unknown")
        severity = state.data.get("severity","medium")
        affected = state.data.get("affected_components",[])
        compliance_rerouted = state.data.get("compliance_rerouted", False)
        research_constraints = state.data.get("research_constraints","")

        if compliance_rerouted:
            self.log(state,
                f"COMPLIANCE RE-ROUTE ACTIVE\n"
                f"  Constraint: {str(state.data.get("research_constraints",""))[:100]}\n"
                f"  Task: Generate ONLY compliance-safe solutions",
                data={"compliance_rerouted": True}
            )
        else:
            self.log(state, f"Searching memory store for similar past incidents...")

        # ── 1. Memory first: check for past incidents ───────────
        past_results = await search_knowledge(f"Past Incident {incident_type} {title[:40]}", top_k=3)
        past_incidents = [r for r in past_results if "Past Incident" in r.get("title","")]

        past_context = ""
        past_resolution_reused = False
        similar_past = None

        if past_incidents:
            top_past = past_incidents[0]
            inc_id = top_past["id"].replace("incident_","").upper() if "incident_" in top_past.get("id","") else top_past.get("id","?")
            self.log(state,
                f"[Memory Agent] Similar incident found — ID: {inc_id}\n"
                f"  Incident: '{top_past['title']}' ({top_past.get('similarity_score',0):.0%} match)\n"
                f"  Previous resolution: {top_past.get('content','')[:180]}\n"
                f"  Action: REUSING RESOLUTION STRATEGY — injecting into research context",
                data={
                    "memory_hit": True,
                    "incident_id": inc_id,
                    "past_incident": top_past["title"],
                    "similarity": top_past.get("similarity_score",0),
                    "content_preview": top_past.get("content","")[:150],
                    "action": "reusing_resolution",
                }
            )
            past_context = (
                f"\n\n=== MEMORY: PAST SIMILAR INCIDENT (REUSE THIS RESOLUTION) ===\n"
                f"Incident: {top_past['title']}\n"
                f"Resolution: {top_past.get('content','')[:500]}\n"
                f"Similarity: {top_past.get('similarity_score',0):.0%}\n"
                f"INSTRUCTION: Build your solutions based on this previous successful resolution."
            )
            past_resolution_reused = True
            similar_past = top_past["title"]
        else:
            self.log(state, "Memory: no similar past incidents found. Searching knowledge base...")

        # ── 2. Internal KB ──────────────────────────────────────
        kb_results = await search_knowledge(f"{title} {description} {incident_type}", top_k=4)
        if kb_results:
            self.log(state,
                f"Internal KB: found {len(kb_results)} relevant documents — "
                f"top match: '{kb_results[0]['title']}' ({kb_results[0].get('similarity_score',0):.0%})"
            )

        # ── 3. External search ──────────────────────────────────
        ext_query = f"{incident_type} {' '.join(affected[:2])} {title[:50]} fix"
        ext_results = await search_external(ext_query, incident_type=incident_type, max_results=4)
        if ext_results:
            sources = list(set(r.get("source","Web") for r in ext_results))
            self.log(state,
                f"External search: {len(ext_results)} results from {', '.join(sources)}"
            )

        # ── 4. Build LLM context ────────────────────────────────
        kb_context = "\n\n".join(
            f"[INTERNAL KB: {r['title']}] (relevance: {r.get('similarity_score',0):.0%})\n{r['content']}"
            for r in kb_results
        ) or "No internal documents matched."

        ext_context = "\n\n".join(
            f"[EXTERNAL: {r.get('source','Web')}] {r.get('title','')}\n{r.get('snippet','')}"
            for r in ext_results[:3]
        ) or "No external results available."

        compliance_section = ""
        if research_constraints:
            compliance_section = f"\n\n=== COMPLIANCE CONSTRAINTS (MANDATORY) ===\n{research_constraints}"

        prompt = (
            f"Research this incident and provide SPECIFIC recommendations:\n\n"
            f"Title: {title}\nType: {incident_type} | Severity: {severity}\n"
            f"Description: {description[:800]}\n"
            f"Affected components: {', '.join(affected) or 'unknown'}\n"
            f"Business impact: {state.data.get('business_impact','unknown')}\n"
            f"Users affected: {state.data.get('estimated_users_affected','unknown')}\n"
            f"{compliance_section}"
            f"\n\n=== INTERNAL KNOWLEDGE BASE ===\n{kb_context}"
            f"{past_context}"
            f"\n\n=== EXTERNAL SOURCES ===\n{ext_context}"
        )

        result = await llm_client.complete_json(prompt, system=self.SYSTEM_PROMPT)

        if result:
            immediate = result.get("recommended_immediate_action","")
            solutions = result.get("solutions",[])
            root_cause = result.get("root_cause_hypothesis","Under investigation")
            confidence = result.get("confidence",0.7)
            requires_esc = result.get("requires_escalation", severity in ("critical","high"))
            reusing = result.get("reusing_past_resolution", past_resolution_reused)
        else:
            solutions = (
                [f"REUSING PAST RESOLUTION: {past_incidents[0].get('content','')[:200]}"]
                if past_incidents
                else ["Check relevant runbook", "Review recent deployments", "Escalate if not resolved in 30min"]
            )
            root_cause = "Unknown — LLM unavailable"
            immediate = "Review system logs and recent changes"
            confidence = 0.3
            requires_esc = severity in ("critical","high")
            reusing = past_resolution_reused
            result = {}

        research = {
            "similar_incidents": [
                {"title": r["title"], "similarity": r.get("similarity_score",0), "category": r.get("category")}
                for r in kb_results
            ],
            "external_results": [
                {"title": r.get("title",""), "url": r.get("url",""), "source": r.get("source","")}
                for r in ext_results
            ],
            "past_incident_found": bool(past_incidents),
            "similar_past_incident": similar_past or result.get("similar_past_incident"),
            "reusing_past_resolution": reusing,
            "suggested_solutions": solutions,
            "knowledge_sources": result.get("references",[r["title"] for r in kb_results]),
            "root_cause_hypothesis": root_cause,
            "estimated_resolution_time": result.get("estimated_resolution_time","Unknown"),
            "requires_escalation": requires_esc,
            "escalation_reason": result.get("escalation_reason",""),
            "confidence": confidence,
            "recommended_immediate_action": immediate,
            "compliance_constrained": compliance_rerouted,
        }
        state.data["research"] = research

        reuse_msg = f"\nREUSING PAST RESOLUTION: Applying solution from '{similar_past}'" if reusing else ""
        comp_msg = "\nNote: Solutions filtered for compliance safety (re-routed)" if compliance_rerouted else ""
        self.log(
            state,
            f"Research complete — {len(kb_results)} KB docs, {len(ext_results)} external, "
            f"{'1 memory hit' if past_incidents else 'no memory hits'}\n"
            f"Root cause: {root_cause[:100]}\n"
            f"Immediate action: {immediate[:100]}\n"
            f"{len(solutions)} solutions generated | Confidence: {confidence:.0%}"
            f"{reuse_msg}{comp_msg}",
            AgentStatus.COMPLETED,
            data={
                "kb_matches": len(kb_results),
                "external_results": len(ext_results),
                "memory_hit": bool(past_incidents),
                "reusing_past_resolution": reusing,
                "past_incident": similar_past,
                "solutions_count": len(solutions),
                "immediate_action": immediate[:80],
                "root_cause": root_cause[:80],
                "confidence": confidence,
                "requires_escalation": requires_esc,
                "compliance_constrained": compliance_rerouted,
            },
        )

        state.completed_steps.append("research")
        return state

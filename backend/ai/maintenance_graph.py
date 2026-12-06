"""LangGraph multi-step AI workflow for maintenance request triage."""

from __future__ import annotations

from typing import Any, Dict, TypedDict

from langgraph.graph import END, StateGraph

from backend.ai.llm_client import AIProcessingService
from backend.schemas.maintenance import AIClassificationResult
from backend.security.auth import sanitize_untrusted_text


class MaintenanceTriageState(TypedDict, total=False):
    description: str
    reported_category: str
    location: str
    emergency_reported: bool
    sanitized_description: str
    injection_flagged: bool
    classification: Dict[str, Any]
    used_live_llm: bool
    safety_escalated: bool


_ai_service = AIProcessingService()


def _node_sanitize(state: MaintenanceTriageState) -> MaintenanceTriageState:
    cleaned, flagged = sanitize_untrusted_text(state.get("description", ""))
    return {
        "sanitized_description": cleaned,
        "injection_flagged": flagged,
    }


def _node_classify(state: MaintenanceTriageState) -> MaintenanceTriageState:
    result, used_live = _ai_service.classify_maintenance(
        description=state.get("sanitized_description", state.get("description", "")),
        reported_category=state.get("reported_category", "General"),
        location=state.get("location", "General Area"),
        emergency_reported=bool(state.get("emergency_reported", False)),
    )
    data = result.model_dump()
    if state.get("injection_flagged"):
        data["prompt_injection_flagged"] = True
        data["human_approval_required"] = True
    return {
        "classification": data,
        "used_live_llm": used_live,
    }


def _node_safety_guard(state: MaintenanceTriageState) -> MaintenanceTriageState:
    classification = dict(state.get("classification", {}))
    validated = AIClassificationResult.model_validate(classification)
    safety_escalated = validated.priority_recommendation == "CRITICAL" or validated.safety_risk == "Critical"
    return {
        "classification": validated.model_dump(),
        "safety_escalated": safety_escalated,
    }


def _build_maintenance_graph():
    graph = StateGraph(MaintenanceTriageState)
    graph.add_node("sanitize_input", _node_sanitize)
    graph.add_node("ai_classify", _node_classify)
    graph.add_node("safety_guard", _node_safety_guard)
    graph.set_entry_point("sanitize_input")
    graph.add_edge("sanitize_input", "ai_classify")
    graph.add_edge("ai_classify", "safety_guard")
    graph.add_edge("safety_guard", END)
    return graph.compile()


maintenance_triage_graph = _build_maintenance_graph()


def run_maintenance_ai_workflow(
    description: str,
    reported_category: str = "General",
    location: str = "General Area",
    emergency_reported: bool = False,
) -> tuple[AIClassificationResult, bool]:
    """Execute the LangGraph maintenance triage pipeline and return validated result."""
    final_state = maintenance_triage_graph.invoke(
        {
            "description": description,
            "reported_category": reported_category,
            "location": location,
            "emergency_reported": emergency_reported,
        }
    )
    validated = AIClassificationResult.model_validate(final_state["classification"])
    return validated, bool(final_state.get("used_live_llm", False))

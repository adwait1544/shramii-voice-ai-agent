from langgraph.graph import StateGraph, END
from src.state import AgentState
from src.agents.calling_agent import calling_agent_node
from src.agents.detail_agent import detail_agent_node
from src.agents.decision_agent import decision_agent_node, human_handoff_node


def route_after_calling(state: AgentState) -> str:
    """Go to detail_agent if customer confirmed (1) or wants to reschedule (3)."""
    if state.get("call_status") in ("confirmed", "reschedule"):
        return "detail_agent"
    return "decision_agent"


def route_after_detail(state: AgentState) -> str:
    """Escalate to human_handoff if urgent, unknown RAG answer, or unclear slot."""
    if state.get("needs_human"):
        return "human_handoff"
    return "decision_agent"


def build_graph():
    workflow = StateGraph(AgentState)

    workflow.add_node("calling_agent", calling_agent_node)
    workflow.add_node("detail_agent", detail_agent_node)
    workflow.add_node("decision_agent", decision_agent_node)
    workflow.add_node("human_handoff", human_handoff_node)

    workflow.set_entry_point("calling_agent")

    workflow.add_conditional_edges(
        "calling_agent",
        route_after_calling,
        {
            "detail_agent": "detail_agent",
            "decision_agent": "decision_agent",
        },
    )

    workflow.add_conditional_edges(
        "detail_agent",
        route_after_detail,
        {
            "human_handoff": "human_handoff",
            "decision_agent": "decision_agent",
        },
    )

    workflow.add_edge("decision_agent", END)
    workflow.add_edge("human_handoff", END)

    return workflow.compile()


agent_graph = build_graph()
from typing import TypedDict, Optional, Dict, Any


class AgentState(TypedDict, total=False):
    """Shared state flowing through the LangGraph workflow."""

    # Input identifiers
    customer_id: int
    customer_name: str
    phone: str
    requested_slot: str

    # Calling Agent inputs/outputs
    dtmf_key: Optional[str]          # "1", "2", "3", "7", or None (no answer)
    call_status: str                 # "confirmed", "cancelled", "reschedule", "wrong_key", "no_answer"
    agent_reply: str                 # Spoken/text message returned to customer

    # Detail Agent inputs/outputs
    customer_text: Optional[str]     # Free text or speech transcript (Hindi or English)
    extracted_details: Dict[str, Any]
    rag_answer: Optional[str]
    needs_human: bool

    # Decision Agent outputs
    route: str                       # "scheduled", "cancelled", "human_handoff", "do_not_call", "retry"
    decision: str
    reason: str                      # One-line reason for each choice
    assigned_technician: Optional[str]
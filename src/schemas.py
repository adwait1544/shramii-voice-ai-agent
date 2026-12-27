from typing import Optional
from pydantic import BaseModel, Field


class RepairDetails(BaseModel):
    """Structured output extracted from Hindi or English customer replies."""

    appliance_problem: Optional[str] = Field(
        default=None,
        description="The appliance issue described by the customer (e.g., 'AC not cooling', 'burning smell')."
    )
    address_landmark: Optional[str] = Field(
        default=None,
        description="Nearby landmark or location hint mentioned by the customer."
    )
    preferred_time_slot: Optional[str] = Field(
        default=None,
        description=(
            "Normalized time slot from: '10AM-12PM', '12PM-2PM', '2PM-4PM', '4PM-6PM'. "
            "Use 'unclear' if the customer gives a vague time like 'after lunch, maybe'."
        )
    )
    is_urgent_safety_hazard: bool = Field(
        default=False,
        description="True if the customer mentions a burning smell, sparks, smoke, shock, or gas leak."
    )
    do_not_call: bool = Field(
        default=False,
        description="True if the customer asks not to be called again (e.g., 'Do not call me again', 'Mujhe call mat karo')."
    )
    changed_mind_cancel: bool = Field(
        default=False,
        description="True if the customer pressed 1 to confirm earlier but now says they won't be home or want to cancel."
    )
    question_for_rag: Optional[str] = Field(
        default=None,
        description="Any FAQ or pricing question the customer asked (e.g., 'How much will the repair cost?')."
    )
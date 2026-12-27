from src.state import AgentState
from src.db.postgres import get_pg_connection
from src.db.mongo import save_transcript

PROMPT_MESSAGE = "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."


def calling_agent_node(state: AgentState) -> AgentState:
    """Node 1: Simulate the IVR call and log every response."""
    customer_id = state["customer_id"]
    phone = state["phone"]
    dtmf_key = state.get("dtmf_key")

    if dtmf_key == "1":
        call_status = "confirmed"
        agent_reply = "Thank you for confirming tomorrow's visit. Please share the appliance problem, a nearby landmark, and your preferred time slot."
    elif dtmf_key == "2":
        call_status = "cancelled"
        agent_reply = "Your visit for tomorrow has been cancelled. We will offer this slot to a waiting list customer."
    elif dtmf_key == "3":
        call_status = "reschedule"
        agent_reply = "No problem! Please tell us the appliance problem, a landmark, and the new time slot you prefer."
    elif dtmf_key is None or str(dtmf_key).strip() == "":
        call_status = "no_answer"
        agent_reply = "No answer from customer. Logged for follow-up retry."
    else:
        call_status = "wrong_key"
        agent_reply = f"You pressed '{dtmf_key}', which is invalid. Please press 1 to confirm, 2 to cancel, or 3 to reschedule."

    # 1. Save structured response in PostgreSQL
    conn = get_pg_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO call_responses (customer_id, dtmf_key, response_status) VALUES (%s, %s, %s);",
        (customer_id, dtmf_key, call_status),
    )
    conn.commit()
    cur.close()
    conn.close()

    # 2. Save raw transcript log in MongoDB
    transcript = f"AGENT: {PROMPT_MESSAGE} | CUSTOMER_DTMF: {dtmf_key} | AGENT_REPLY: {agent_reply}"
    if state.get("customer_text"):
        transcript += f" | CUSTOMER_SPEECH: {state['customer_text']}"
    save_transcript(customer_id, phone, transcript, dtmf_key)

    return {
        **state,
        "call_status": call_status,
        "agent_reply": agent_reply,
    }
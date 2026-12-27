from datetime import date, timedelta
import psycopg2
from src.state import AgentState
from src.db.postgres import get_pg_connection
from src.db.mongo import save_decision_log

ALL_SLOTS = ["10AM-12PM", "12PM-2PM", "2PM-4PM", "4PM-6PM"]
MAX_RETRY_ATTEMPTS = 2


def _assign_technician(customer_id: int, time_slot: str, reason: str):
    """Try to assign an available technician in Postgres. Returns tech name or None if slot is full."""
    tomorrow = date.today() + timedelta(days=1)
    conn = get_pg_connection()
    cur = conn.cursor()

    cur.execute("SELECT id, name FROM technicians ORDER BY id;")
    techs = cur.fetchall()

    for tech_id, tech_name in techs:
        try:
            cur.execute(
                """
                INSERT INTO final_schedule (technician_id, customer_id, visit_date, time_slot, status, reason)
                VALUES (%s, %s, %s, %s, %s, %s);
                """,
                (tech_id, customer_id, tomorrow, time_slot, "confirmed", reason),
            )
            conn.commit()
            cur.close()
            conn.close()
            return tech_name
        except psycopg2.IntegrityError:
            # UNIQUE constraint prevented double-booking; try next technician
            conn.rollback()
            continue

    cur.close()
    conn.close()
    return None


def _find_alternative_free_slots(exclude_slot: str):
    """Return all slots tomorrow that still have at least one unbooked technician."""
    tomorrow = date.today() + timedelta(days=1)
    conn = get_pg_connection()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM technicians;")
    total_techs = cur.fetchone()[0]

    free_slots = []
    for slot in ALL_SLOTS:
        if slot == exclude_slot:
            continue
        cur.execute(
            "SELECT COUNT(*) FROM final_schedule WHERE visit_date = %s AND time_slot = %s AND status = 'confirmed';",
            (tomorrow, slot),
        )
        booked = cur.fetchone()[0]
        if booked < total_techs:
            free_slots.append(slot)

    cur.close()
    conn.close()
    return free_slots


def _count_retry_attempts(customer_id: int) -> int:
    """Count how many wrong_key or no_answer attempts this customer has in call_responses."""
    conn = get_pg_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT COUNT(*) FROM call_responses WHERE customer_id = %s AND response_status IN ('wrong_key', 'no_answer');",
        (customer_id,),
    )
    count = cur.fetchone()[0]
    cur.close()
    conn.close()
    return count


def _fill_from_waitlist(freed_slot: str):
    """Assign the highest-priority waiting list customer to a freed slot."""
    conn = get_pg_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, customer_id FROM waiting_list WHERE assigned = FALSE ORDER BY priority ASC LIMIT 1;"
    )
    row = cur.fetchone()
    if not row:
        cur.close()
        conn.close()
        return None

    wl_id, wl_customer_id = row
    tech_name = _assign_technician(wl_customer_id, freed_slot, f"Backfilled freed slot {freed_slot} from waiting list.")
    if tech_name:
        cur.execute("UPDATE waiting_list SET assigned = TRUE WHERE id = %s;", (wl_id,))
        conn.commit()
    cur.close()
    conn.close()
    return (wl_customer_id, tech_name) if tech_name else None


def decision_agent_node(state: AgentState) -> AgentState:
    """Node 3: Apply business rules, update Postgres schedule, and log one-line reason to MongoDB."""
    customer_id = state["customer_id"]
    call_status = state.get("call_status")
    details = state.get("extracted_details") or {}
    requested_slot = details.get("preferred_time_slot") or state.get("requested_slot")

    route = "scheduled"
    decision = "pending"
    reason = ""
    assigned_tech = None
    extra = {}

    # Case 8: Do not call again
    if details.get("do_not_call"):
        conn = get_pg_connection()
        cur = conn.cursor()
        cur.execute("UPDATE customers SET do_not_call = TRUE WHERE id = %s;", (customer_id,))
        conn.commit()
        cur.close()
        conn.close()
        route, decision, reason = (
            "do_not_call",
            "Opted out",
            "Customer requested not to be called again; flagged do_not_call=TRUE.",
        )

    # Case 1 & 2: Wrong key or no answer (with 2-attempt retry limit)
    elif call_status in ("wrong_key", "no_answer"):
        attempts = _count_retry_attempts(customer_id)
        extra["retry_attempts"] = attempts
        if attempts >= MAX_RETRY_ATTEMPTS:
            route = "human_handoff"
            decision = f"Escalated after {attempts} failed attempts"
            reason = (
                f"Call ended with '{call_status}' ({attempts}/{MAX_RETRY_ATTEMPTS} attempts reached); "
                "escalated to human agent."
            )
        else:
            route = "retry"
            decision = f"Queued for retry ({attempts}/{MAX_RETRY_ATTEMPTS})"
            reason = (
                f"Call ended with status '{call_status}'; scheduled for retry "
                f"(attempt {attempts}/{MAX_RETRY_ATTEMPTS})."
            )

    # Case 3: Cancelled (via key 2 or after pressing 1)
    elif call_status == "cancelled" or details.get("changed_mind_cancel"):
        route = "cancelled"
        backfill = _fill_from_waitlist(state.get("requested_slot"))
        if backfill:
            wl_cid, wl_tech = backfill
            decision = "Cancelled & backfilled"
            reason = f"Customer cancelled; freed slot reassigned to waitlist customer #{wl_cid} with {wl_tech}."
        else:
            decision = "Cancelled"
            reason = "Customer cancelled; no waiting list customer available to backfill."

    # Normal confirmation / reschedule -> try assigning a technician
    else:
        assigned_tech = _assign_technician(customer_id, requested_slot, f"Assigned to {requested_slot}.")
        extra["assigned_tech"] = assigned_tech
        if assigned_tech:
            route = "scheduled"
            decision = f"Scheduled with {assigned_tech}"
            reason = f"Confirmed for {requested_slot} and assigned to {assigned_tech}."
        else:
            # Case 5: Slot full -> offer up to 2 free alternative slots before human handoff
            alt_slots = _find_alternative_free_slots(requested_slot)[:2]
            extra["offered_slots"] = alt_slots
            if alt_slots:
                offered = ", ".join(alt_slots)
                route = "human_handoff"
                decision = f"Offered alternative slot(s): {offered} -> Human handoff"
                reason = (
                    f"All 3 technicians are already booked for {requested_slot}. "
                    f"Offered free alternative slot(s): {offered}; escalated to human to confirm."
                )
            else:
                route = "human_handoff"
                decision = "Escalated (all slots full)"
                reason = (
                    f"All 3 technicians are booked for {requested_slot} and no other slots are free tomorrow; "
                    "sent to human."
                )

    save_decision_log(customer_id, route, decision, reason, extra)

    return {
        **state,
        "route": route,
        "decision": decision,
        "reason": reason,
        "assigned_technician": assigned_tech,
    }


def human_handoff_node(state: AgentState) -> AgentState:
    """Dedicated node for urgent safety hazards, unknown RAG answers, or unclear slots."""
    customer_id = state["customer_id"]
    details = state.get("extracted_details") or {}

    if details.get("is_urgent_safety_hazard"):
        reason = "Urgent safety hazard reported (burning smell/smoke/sparks); escalated to human immediately."
    elif state.get("rag_answer"):
        reason = "Question not found in FAQ/price list; escalated to human specialist."
    elif details.get("preferred_time_slot") == "unclear":
        reason = "Customer gave an ambiguous time slot; escalated to human for clarification."
    else:
        reason = "Unclear case; escalated to human agent."

    decision = "Sent to human handoff"
    save_decision_log(customer_id, "human_handoff", decision, reason, {"rag_answer": state.get("rag_answer")})

    return {
        **state,
        "route": "human_handoff",
        "decision": decision,
        "reason": reason,
    }
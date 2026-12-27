import sys
import os
from datetime import date, timedelta

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.graph import agent_graph
from src.db.postgres import get_pg_connection, get_tomorrow_schedule_by_technician
from src.db.mongo import get_human_handoff_cases, clear_test_collections


def fill_slot_for_test(slot: str):
    """Book all remaining free technicians with distinct customers so Case 5 hits a truly full slot."""
    import psycopg2

    tomorrow = date.today() + timedelta(days=1)
    dummy_customers = [10, 12, 13]
    cust_idx = 0
    conn = get_pg_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM technicians ORDER BY id;")
    tech_ids = [r[0] for r in cur.fetchall()]
    for tech_id in tech_ids:
        cid = dummy_customers[cust_idx % len(dummy_customers)]
        try:
            cur.execute(
                """
                INSERT INTO final_schedule (technician_id, customer_id, visit_date, time_slot, status, reason)
                VALUES (%s, %s, %s, %s, %s, %s);
                """,
                (tech_id, cid, tomorrow, slot, "confirmed", "Pre-booked to simulate a full slot."),
            )
            conn.commit()
            cust_idx += 1
        except psycopg2.IntegrityError:
            conn.rollback()
    cur.close()
    conn.close()


TEST_CASES = [
    {
        "label": "Normal Confirm (Success Trace)",
        "input": {
            "customer_id": 1,
            "customer_name": "Aarav Mehta",
            "phone": "+919800000001",
            "requested_slot": "10AM-12PM",
            "dtmf_key": "1",
            "customer_text": "Mera AC thanda nahi kar raha, City Mall ke paas, 10AM-12PM slot theek hai.",
        },
    },
    {
        "label": "Case 1: Presses 7 (Wrong Key)",
        "input": {
            "customer_id": 2,
            "customer_name": "Priya Nair",
            "phone": "+919800000002",
            "requested_slot": "10AM-12PM",
            "dtmf_key": "7",
            "customer_text": "",
        },
    },
    {
        "label": "Case 2: Does Not Answer",
        "input": {
            "customer_id": 3,
            "customer_name": "Rohan Gupta",
            "phone": "+919800000003",
            "requested_slot": "10AM-12PM",
            "dtmf_key": None,
            "customer_text": "",
        },
    },
    {
        "label": "Case 3: Presses 1, then says 'Actually, I will not be home'",
        "input": {
            "customer_id": 4,
            "customer_name": "Sneha Joshi",
            "phone": "+919800000004",
            "requested_slot": "12PM-2PM",
            "dtmf_key": "1",
            "customer_text": "Actually, I will not be home tomorrow. Please cancel.",
        },
    },
    {
        "label": "Case 4: Ambiguous Time ('Come sometime after lunch, maybe')",
        "input": {
            "customer_id": 5,
            "customer_name": "Vikram Singh",
            "phone": "+919800000005",
            "requested_slot": "12PM-2PM",
            "dtmf_key": "3",
            "customer_text": "Microwave not heating, near Central School. Come sometime after lunch, maybe.",
        },
    },
    {
        "label": "Case 5: Asks for a Slot That Is Already Full",
        "input": {
            "customer_id": 7,
            "customer_name": "Karan Malhotra",
            "phone": "+919800000007",
            "requested_slot": "10AM-12PM",
            "dtmf_key": "3",
            "customer_text": "Fridge door not sealing, near Shiv Temple, I want 10AM-12PM.",
        },
    },
    {
        "label": "Case 6: Reports a Burning Smell (Urgent Safety Hazard)",
        "input": {
            "customer_id": 6,
            "customer_name": "Ananya Desai",
            "phone": "+919800000006",
            "requested_slot": "12PM-2PM",
            "dtmf_key": "1",
            "customer_text": "There is a burning smell coming from my washing machine!",
        },
    },
    {
        "label": "Case 7: Asks 'How much will the repair cost?' (Unknown RAG)",
        "input": {
            "customer_id": 8,
            "customer_name": "Neha Kulkarni",
            "phone": "+919800000008",
            "requested_slot": "2PM-4PM",
            "dtmf_key": "1",
            "customer_text": "AC remote not responding, opposite Post Office. How much will the repair cost?",
        },
    },
    {
        "label": "Case 8: Says 'Do not call me again'",
        "input": {
            "customer_id": 9,
            "customer_name": "Arjun Reddy",
            "phone": "+919800000009",
            "requested_slot": "4PM-6PM",
            "dtmf_key": "1",
            "customer_text": "Do not call me again.",
        },
    },
]


def main():
    clear_test_collections()
    print("=" * 70)
    print("RUNNING VOICE AI AGENT TEST SUITE")
    print("=" * 70)

    for tc in TEST_CASES:
        print(f"\n>>> {tc['label']}")
        if tc["label"].startswith("Case 5"):
            fill_slot_for_test("10AM-12PM")
        result = agent_graph.invoke(tc["input"])
        print(f"    Route    : {result.get('route')}")
        print(f"    Decision : {result.get('decision')}")
        print(f"    Reason   : {result.get('reason')}")
        if result.get("rag_answer"):
            print(f"    RAG      : {result.get('rag_answer')}")

    print("\n" + "=" * 70)
    print("POSTGRESQL DEMO QUERY: Tomorrow's Schedule by Technician")
    print("=" * 70)
    for row in get_tomorrow_schedule_by_technician():
        print(dict(row))

    print("\n" + "=" * 70)
    print("MONGODB DEMO QUERY: Cases Sent to Human Handoff")
    print("=" * 70)
    for doc in get_human_handoff_cases():
        print(doc)


if __name__ == "__main__":
    main()
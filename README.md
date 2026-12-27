# Shramii Voice AI Agent — Home Appliance Repair Scheduling

A multi-agent **LangGraph** voice AI workflow that automates outbound confirmation calls for home appliance repair visits, extracts structured details from Hindi/English responses, answers FAQs via **RAG**, builds conflict-free technician schedules in **PostgreSQL**, logs full audit trails in **MongoDB**, and traces every run in **LangSmith**.

---

## Scenario

A home appliance repair service has **10 visits booked for tomorrow**, **3 technicians**, and a **waiting list of 4 customers** (mock data). The system calls each customer ahead of time to confirm, cancel, or reschedule so technicians do not arrive at locked or unready homes.

---

## Architecture & Agent Flow

```mermaid
flowchart TD
    START([Outbound Call Trigger]) --> CALL[1. Calling Agent<br/>IVR DTMF: 1 Confirm, 2 Cancel, 3 Reschedule]
    CALL -->|1 Confirm / 3 Reschedule| DETAIL[2. Detail Agent<br/>LangChain + Gemini Structured JSON + RAG]
    CALL -->|2 Cancel / Wrong Key / No Answer| DECIDE[3. Decision Agent<br/>Schedule, Retry Limit, Waitlist Backfill]
    DETAIL -->|Safety Hazard / Unknown RAG / Unclear Slot| HANDOFF[Human Handoff Node<br/>Log Reason & Escalate]
    DETAIL -->|Clear Details| DECIDE
    DECIDE -->|Slot Full / Retry Limit Reached| HANDOFF
    DECIDE --> END([End])
    HANDOFF --> END
```

### Agents
1. **Calling Agent (`src/agents/calling_agent.py`)**: Simulates the IVR prompt (*"Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."*), replies to every choice (including wrong keys and no answer), and logs every response to PostgreSQL and MongoDB.
2. **Detail Agent (`src/agents/detail_agent.py`)**: Uses **LangChain** + **`gemini-3.5-flash-lite`** with Pydantic structured output (`RepairDetails`) to parse English, Hindi, or Hinglish replies into structured JSON (appliance problem, landmark, preferred time slot, safety flags, opt-out flags). Queries **Chroma RAG** (`gemini-embedding-001`) against `data/faq_and_prices.md` for customer questions, escalating unknown questions to a human.
3. **Decision Agent (`src/agents/decision_agent.py`)**: Builds tomorrow's schedule—assigns free technicians, prevents double-booking, backfills freed slots from the waiting list, enforces a 2-attempt retry limit on failed calls, offers up to 2 free alternative slots when a requested slot is full, and logs a one-line reason for every decision.

---

## Database Design: Why PostgreSQL + MongoDB?

| Database | Data Stored | Why It Belongs Here |
| :--- | :--- | :--- |
| **PostgreSQL** | `customers`, `technicians`, `visits`, `waiting_list`, `call_responses`, `final_schedule` | **Relational integrity & ACID transactions.** Scheduling requires strict guarantees: composite `UNIQUE` constraints prevent double-booking either a technician or a customer in the same slot even under concurrent updates, and foreign keys keep customers, visits, and waitlist priorities consistent. |
| **MongoDB** | `call_transcripts`, `extracted_json`, `agent_decision_logs` | **Flexible document storage & audit logs.** Call transcripts, bilingual LLM extractions, RAG fallbacks, and decision metadata vary across edge cases. A document store captures nested payloads cleanly without rigid schema migrations. |

### Double-Booking Prevention
PostgreSQL enforces two composite unique constraints on `final_schedule`:
```sql
CONSTRAINT unique_tech_slot UNIQUE (technician_id, time_slot, visit_date),
CONSTRAINT unique_customer_slot UNIQUE (customer_id, time_slot, visit_date)
```
When `decision_agent.py` attempts to book a slot, any collision raises `psycopg2.IntegrityError`, rolls back safely, and moves to the next available technician (or offers up to 2 free alternative slots and escalates to a human if all 3 technicians are booked).

---

## Tech Stack & Key Engineering Decisions

- **Orchestration:** LangGraph (`StateGraph` with typed `AgentState`, conditional edges, and a dedicated `human_handoff` branch).
- **LLM & Embeddings:** `gemini-3.5-flash-lite` (structured JSON extraction) and `gemini-embedding-001` (RAG embeddings in Chroma).
- **Databases:** PostgreSQL (Neon) + MongoDB (Atlas).
- **Observability:** LangSmith (`LANGCHAIN_TRACING_V2=true`; AWS US endpoint supported via `LANGCHAIN_ENDPOINT`).
- **Telephony Boundary:** IVR/DTMF inputs are simulated locally in `src/agents/calling_agent.py` for deterministic testing of all edge cases. See [`docs/integration_design.md`](docs/integration_design.md) for the production `POST /webhooks/call-status` contract for Twilio/Exotel.

---

## Project Structure

```text
voice-ai-agent/
├── data/
│   ├── faq_and_prices.md         # Short FAQ & inspection fee list for RAG
│   ├── finetune_samples.jsonl    # 10 Hindi/English -> JSON training examples
│   └── seed_data.py              # Initializes Postgres tables & seeds mock data
├── docs/
│   └── integration_design.md     # 1-page integration diagram, APIs, webhooks & failure handling
├── src/
│   ├── agents/
│   │   ├── calling_agent.py      # Node 1: IVR simulation & call logging
│   │   ├── detail_agent.py       # Node 2: Bilingual JSON extraction + RAG
│   │   └── decision_agent.py     # Node 3: Scheduling, waitlist backfill & human handoff
│   ├── db/
│   │   ├── postgres.py           # PostgreSQL connection, schema & schedule query
│   │   └── mongo.py              # MongoDB logging, test cleanup & human-handoff query
│   ├── rag/
│   │   └── retriever.py          # Chroma vector store & FAQ retriever
│   ├── graph.py                  # LangGraph StateGraph wiring
│   ├── schemas.py                # Pydantic RepairDetails schema
│   └── state.py                  # Typed AgentState definition
├── run_tests.py                  # Runs all 8 required test cases + both DB demo queries
├── requirements.txt              # Python dependencies
├── docker-compose.yml            # Local DB setup option
└── README.md
```

---

## Setup & Running Locally

### 1. Clone & Create Virtual Environment
```bash
git clone [https://github.com/adwait1544/shramii-voice-ai-agent.git](https://github.com/adwait1544/shramii-voice-ai-agent.git)
cd shramii-voice-ai-agent
python -m venv venv
```

Activate the virtual environment:
- **Windows (PowerShell):** `venv\Scripts\activate`
- **macOS/Linux:** `source venv/bin/activate`

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables
Create a `.env` file in the project root:
```env
GOOGLE_API_KEY=your_gemini_api_key
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your_langsmith_api_key
LANGCHAIN_PROJECT=shramii-voice-agent
# Required only if your LangSmith workspace is in the AWS US region (aws.smith.langchain.com):
# LANGCHAIN_ENDPOINT=[https://aws.api.smith.langchain.com](https://aws.api.smith.langchain.com)
# LANGSMITH_ENDPOINT=[https://aws.api.smith.langchain.com](https://aws.api.smith.langchain.com)
POSTGRES_URI=postgresql://user:password@host/dbname?sslmode=require
MONGO_URI=mongodb+srv://user:password@cluster.mongodb.net/?retryWrites=true&w=majority
```

### 4. Seed Mock Data & Run the Test Suite
```bash
python data/seed_data.py
python run_tests.py
```

`run_tests.py` resets the demo MongoDB collections before each run for idempotency, executes the full test suite, and prints:
1. Route, decision, and one-line reason for every test case.
2. **PostgreSQL Demo Query:** Tomorrow's schedule grouped by technician.
3. **MongoDB Demo Query:** All cases routed to `human_handoff`.

---

## Test Cases Covered

| Case | Customer Behaviour | System Outcome |
| :---: | :--- | :--- |
| **Base** | Confirms in Hinglish (`10AM-12PM`) | Extracts JSON, schedules technician in PostgreSQL |
| **1** | Presses `7` (wrong key) | Logs `wrong_key`, queues retry (escalates to human after 2 attempts) |
| **2** | Does not answer | Logs `no_answer`, queues retry (escalates to human after 2 attempts) |
| **3** | Presses `1`, then says *"Actually, I will not be home"* | Cancels visit & automatically backfills freed slot from waiting list |
| **4** | Says *"Come sometime after lunch, maybe"* | Marks slot `unclear` → routes to `human_handoff` |
| **5** | Asks for a slot that is already full | Detects full slot via Postgres, offers up to 2 free alternative slots → `human_handoff` |
| **6** | Reports a burning smell from the appliance | Flags `is_urgent_safety_hazard=True` → immediate `human_handoff` |
| **7** | Asks *"How much will the repair cost?"* | RAG detects unknown repair cost → polite fallback + `human_handoff` |
| **8** | Says *"Do not call me again"* | Updates `do_not_call=TRUE` in PostgreSQL & logs opt-out |

---

## Additional Deliverables

- **Integration Design:** [`docs/integration_design.md`](docs/integration_design.md)
- **Fine-Tuning Samples (10 Hindi/English JSONL):** [`data/finetune_samples.jsonl`](data/finetune_samples.jsonl)
- **LangSmith Traces:**
  - Successful Trace (Normal Confirm — Aarav Mehta): [View Trace](https://aws.smith.langchain.com/public/02545ec2-f908-43d9-94a9-cd616d6ecebf/r/01a2b7a5-6eb7-7471-bf85-0a3dfae81ecf?start_time=2026-12-27T13%3A16%3A42.039234Z)
  - Escalated Trace (Case 5: Slot Full → Human Handoff — Karan Malhotra): [View Trace](https://aws.smith.langchain.com/public/222286d3-f1c7-4eb2-af96-6c8c02e8f95f/r/01a2b7a5-d304-73b7-944a-0592fd8ea37c?start_time=2026-12-27T13%3A17%3A07.716814Z)

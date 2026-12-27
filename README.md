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

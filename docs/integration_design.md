# Integration Design: Plugging the Voice AI Agent into a Booking Platform

## Architecture Diagram

```mermaid
flowchart LR
    BP[Existing Booking Platform] -->|POST /api/calls/trigger| ORCH[Voice Agent Orchestrator\nLangGraph]
    ORCH -->|Outbound Call| TEL[Telephony Provider\nTwilio / Exotel]
    TEL -->|POST /webhooks/call-status\nDTMF / Speech| ORCH
    ORCH --> PG[(PostgreSQL\nSchedule, Visits, Waitlist)]
    ORCH --> MG[(MongoDB\nTranscripts, JSON, Decision Logs)]
    ORCH -->|GET /api/schedule/tomorrow| BP
    ORCH -->|Alert Webhook| HUM[Human Ops Dashboard]
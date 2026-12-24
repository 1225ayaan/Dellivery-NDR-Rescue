# Dellivery NDR Rescue

A multilingual delivery recovery platform that helps reduce failed delivery attempts by engaging customers, collecting delivery preferences, and coordinating recovery actions through a Transport Management System (TMS).

Built for India AI Open — Round 2, Forward Deployed Engineer Build.

## Problem

Failed delivery attempts create additional operational costs, increase Return-to-Origin (RTO) rates, and require manual follow-up by support teams.

Dellivery NDR Rescue provides a structured workflow to:

- Start conversations for open Non-Delivery Reports (NDRs).
- Communicate in English, Hindi, Hinglish, and Tamil.
- Collect customer delivery preferences.
- Schedule delivery reattempts.
- Validate corrected addresses and PIN-code serviceability.
- Handle prepaid confirmation and customer opt-outs.
- Transfer conversations to human operators.
- Track conversations and shipment timelines.

## Architecture

The application uses a Flask backend, SQLite persistence, a rule-based conversation agent, and a TMS integration client.

Main components:

- `app/agents/` — multilingual conversation logic.
- `app/routes/` — evaluation API and operations dashboard routes.
- `app/services/` — TMS API client.
- `app/models/` — database and repository layer.
- `app/templates/` — operations dashboard interface.
- `tests/` — automated test suite.
- `docs/` — discovery documentation.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the architecture and implementation details.

## Implemented Features

### Conversation Agent

- English, Hindi, Hinglish, and Tamil support.
- NDR-reason-based opening messages.
- Structured customer response handling.
- Delivery reattempt date and slot validation.
- Address collection and PIN-code serviceability checks.
- Prepaid confirmation flow.
- STOP opt-out handling.
- Human handoff for selected cases.

### TMS Integration

- Shipment and NDR retrieval.
- Paginated NDR retrieval.
- Retry and backoff handling.
- Rate limiting.
- Idempotency keys for write operations.
- Reattempt scheduling.
- Address updates.
- Payment-mode updates.
- Opt-out writeback.

### Operations Dashboard

- Conversation listing and filtering.
- Conversation details and message history.
- Shipment timeline visibility.
- Operational metrics.
- Human takeover action.

When a conversation is assigned to a human operator, subsequent customer messages are stored without generating automated agent replies.

## Technology Stack

- Python
- Flask
- SQLite
- Requests
- HTML, CSS, JavaScript
- Pytest

## Local Setup

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd Dellivery-NDR-Rescue
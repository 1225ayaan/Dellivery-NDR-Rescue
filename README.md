
# Dellivery NDR Rescue

A multilingual delivery recovery platform built to reduce failed delivery attempts by engaging customers, collecting delivery preferences, and coordinating recovery actions through a Transport Management System (TMS).

Built for India AI Open — Round 2, Forward Deployed Engineer Build.

## Problem Statement

Failed delivery attempts increase Return-to-Origin (RTO) rates, operational costs, and manual workload for delivery support teams.

Dellivery NDR Rescue provides a structured workflow to:

- Retrieve open Non-Delivery Reports (NDRs) from the TMS.
- Start customer conversations based on delivery failure reasons.
- Communicate in English, Hindi, Hinglish, and Tamil.
- Collect customer delivery preferences.
- Coordinate delivery recovery actions through the TMS.
- Support human takeover when automated handling is insufficient.
- Maintain conversation history and shipment timelines.

## Architecture

The application uses a Flask backend, a rule-based multilingual conversation agent, a TMS integration client, and a database repository.

### Storage

- SQLite is used for local development and automated tests.
- Neon PostgreSQL is used for production persistence.
- TMS credentials stored for conversations are encrypted using Fernet.

### Project Structure

- `app/agents/` — multilingual conversation agent.
- `app/routes/` — evaluation API and operations dashboard routes.
- `app/services/` — TMS API integration client.
- `app/models/` — database and repository layer.
- `app/templates/` — operations dashboard templates.
- `tests/` — automated test suite.
- `docs/` — discovery and project documentation.
- `wsgi.py` — production WSGI application entry point.

See [ARCHITECTURE.md](ARCHITECTURE.md) for further implementation details.

## Implemented Features

### 1. Conversation Agent

- English, Hindi, Hinglish, and Tamil language support.
- NDR-reason-based opening messages.
- Structured customer response handling.
- Delivery reattempt date and slot handling.
- Address and payment preference flows.
- Customer opt-out handling.
- Human handoff support.

### 2. TMS Integration

- Shipment and NDR retrieval.
- Paginated NDR retrieval.
- Retry and backoff handling.
- Rate limiting.
- Idempotency keys for write operations.
- Delivery recovery writebacks.

### 3. Operations Dashboard

- Conversation listing and filtering.
- Conversation details and message history.
- Shipment timeline visibility.
- Operational metrics.
- Human takeover action.

### 4. Evaluation API

- Start a conversation for an AWB.
- Process customer replies.
- Coordinate applicable TMS actions.
- Return conversation messages through REST endpoints.

## Technology Stack

- Python 3
- Flask
- SQLite
- PostgreSQL (Neon)
- Psycopg
- Requests
- Cryptography (Fernet)
- HTML, CSS, JavaScript
- Pytest
- Vercel

## Local Setup

### Prerequisites

- Python 3
- Git
- Access to the TMS sandbox API

### 1. Clone the repository

```bash
git clone https://github.com/1225ayaan/Dellivery-NDR-Rescue.git
cd Dellivery-NDR-Rescue
```

### 2. Create and activate a virtual environment

For Windows Git Bash:

```bash
python -m venv .venv
source .venv/Scripts/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local environment file:

```bash
cp .env.example .env
```

Configure the required values in `.env`:

```env
SECRET_KEY=your-secret-key
TMS_BASE_URL=https://d2fx6o52qv8n2b.cloudfront.net
TMS_API_KEY=your-tms-api-key
ENABLE_EVAL_ENDPOINTS=true
DATABASE_PATH=instance/dellivery.db
DATABASE_URL=
TMS_CREDENTIAL_ENCRYPTION_KEY=your-fernet-key
```

For local SQLite development, leave `DATABASE_URL` empty.

Use your own valid credentials. Do not share secrets publicly or commit `.env` to GitHub.

### 5. Run the application

```bash
python run.py
```

The local application is available at:

- Health check: http://127.0.0.1:5000/health
- Operations dashboard: http://127.0.0.1:5000/ops

### 6. Run automated tests

```bash
python -m pytest -v
```

## Evaluation API

The evaluation endpoints are enabled when:

```env
ENABLE_EVAL_ENDPOINTS=true
```

### Start a conversation

**Endpoint**

```http
POST /api/eval/conversations
Content-Type: application/json
```

**Request**

```json
{
  "awb": "YOUR_AWB",
  "tms_api_key": "YOUR_TMS_API_KEY"
}
```

The endpoint retrieves the applicable open NDR and starts a conversation.

### Send a customer reply

**Endpoint**

```http
POST /api/eval/conversations/CONVERSATION_ID/messages
Content-Type: application/json
```

**Request**

```json
{
  "text": "Please try delivery tomorrow morning."
}
```

The endpoint processes the customer reply and returns the resulting conversation messages after applicable processing and TMS writeback.

## Production Deployment

The application is deployed on Vercel.

**Production URL**

Customer chat: https://dellivery-ndr-rescue-app-drab.vercel.app/chat

Operations dashboard: https://dellivery-ndr-rescue-app-drab.vercel.app/ops

**Health endpoint**

https://dellivery-ndr-rescue-app-drab.vercel.app/health

Production environment variables are configured through Vercel:

- `DATABASE_URL`
- `SECRET_KEY`
- `TMS_BASE_URL`
- `ENABLE_EVAL_ENDPOINTS`
- `TMS_CREDENTIAL_ENCRYPTION_KEY`

Production database: Neon PostgreSQL.

## Documentation

- [Architecture Documentation](ARCHITECTURE.md)
- [Discovery Documentation](docs/discovery.md)

## Security

- Local environment files must not be committed to version control.
- TMS API credentials must not be exposed in logs or public responses.
- Stored TMS credentials are encrypted before database persistence.
- Production secrets must be configured through environment variables.
- Customer information should be handled carefully and must not be unnecessarily exposed.


## Test Access

The public demo does not include shared or hardcoded customer credentials.

To test customer conversations:
- Open the `/chat` page.
- Use a valid challenge TMS sandbox API key.
- Use an AWB associated with an open NDR in the sandbox.
- Never use or publish personal API keys or production secrets.

Operations dashboard:
- Open `/ops`.
- Dashboard data is backed by the configured application database.

## Feature Status

Implemented:
- Multilingual rule-based customer conversation flows (English, Hindi, Hinglish, Tamil).
- TMS NDR and shipment retrieval.
- Reattempt preference collection and confirmation flow.
- Address and payment preference workflows.
- Customer opt-out and human takeover.
- Conversation persistence and shipment timeline.
- Operations dashboard and REST evaluation endpoints.

Known limitations:
- No background NDR polling or automated reminder scheduler.
- No confirmed physical delivery outcome tracking.
- Sandbox writeback and delivery outcomes depend on TMS availability and response.
- Dashboard metrics depend on recorded conversation outcomes.

## AI Usage Log

AI assistance was used during development for:
- Reviewing implementation approaches and debugging.
- Suggesting test cases and helping interpret test failures.
- Reviewing documentation and improving clarity.

The project code, integration decisions, testing, and final implementation were reviewed and validated by the developer. The conversation agent uses deterministic, rule-based logic and does not rely on a third-party LLM at runtime.


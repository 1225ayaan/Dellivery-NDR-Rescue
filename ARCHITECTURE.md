# Dellivery NDR Rescue â€” System Architecture

## 1. Overview

Dellivery NDR Rescue is a delivery recovery system designed to reduce failed deliveries and Return to Origin (RTO) cases through automated customer conversations and reliable Transport Management System (TMS) updates.

The system helps delivery operations teams contact customers, understand delivery issues, collect structured responses, and schedule appropriate actions.

The architecture prioritizes reliability, customer privacy, idempotent operations, and human oversight.

## 2. High-Level Architecture

The system is organized into the following components:

1. **Flask API:** Exposes health, evaluation, and conversation endpoints.
2. **TMS Integration Client:** Communicates with the external TMS API.
3. **Conversation Agent:** Handles customer responses and selects appropriate recovery actions.
4. **SQLite Database:** Stores NDR records, conversations, messages, and action timelines.
5. **Operations Dashboard:** Allows staff to monitor conversations and take over when needed.
6. **Evaluation Harness:** Tests conversation outcomes against the provided sample dataset.

## 3. System Data Flow

### A. NDR Discovery

- The system polls the TMS API for open NDR records.
- Records are retrieved using pagination.
- API rate limits and temporary failures are handled by the TMS client.
- Retrieved records are stored locally for processing.

### B. Conversation Processing

- A conversation is initiated for an eligible shipment.
- The agent identifies the delivery failure reason.
- The customer receives a response in the appropriate supported language.
- The agent collects the information required to resolve the issue.

### C. Recovery Actions

Depending on the customer's response, the system can:

- Schedule a delivery reattempt.
- Validate a corrected address and pincode before updating it.
- Request a switch from COD to prepaid.
- Confirm RTO when the customer refuses the shipment.
- Process an opt-out request when the customer sends STOP.

### D. TMS Write-back

- The selected action is validated before execution.
- The TMS client sends the appropriate API request.
- Write operations use idempotency keys to prevent duplicate actions.
- Successful actions are recorded in the shipment timeline.
- The customer receives confirmation only after the TMS operation succeeds.

## 4. Backend Components

### Flask Application

The Flask application provides the HTTP API and coordinates the system components.

Important endpoints:

- `GET /health` â€” Service health check.
- `POST /api/eval/conversations` â€” Starts an evaluation conversation.
- `POST /api/eval/conversations/{id}/messages` â€” Processes a customer message.

Evaluation endpoints are controlled using the `ENABLE_EVAL_ENDPOINTS` environment variable.

### TMS Client

The TMS client is responsible for:

- Bearer-token authentication.
- NDR discovery and pagination.
- Shipment lookups.
- Pincode serviceability checks.
- Reattempt scheduling.
- Address updates.
- Prepaid conversion.
- RTO confirmation.
- Customer opt-out.
- Retry handling and rate limiting.

### Conversation Agent

The conversation agent follows a structured, rule-based workflow.

It considers:

- Delivery failure reason.
- Customer language.
- Customer response.
- Required information.
- Allowed recovery actions.

The initial implementation prioritizes deterministic workflows and controlled responses rather than sending customer PII to third-party LLM services.

## 5. Data Storage

SQLite is planned for local persistence.

The database will maintain:

- Shipment and NDR references.
- Conversation status.
- Customer messages.
- Agent responses.
- Recovery outcomes.
- TMS write-back status.
- Shipment action timeline.
- Human takeover status.

Sensitive customer information must be protected and excluded from application logs and external AI prompts.

## 6. Operations Dashboard

The operations dashboard is designed to provide:

- Live NDR and conversation lists.
- Filtering by status and failure reason.
- Conversation history.
- Human takeover controls.
- Resolution status.
- Contacted and rescued shipment metrics.
- Median resolution time.
- Estimated cost per rescued shipment.

## 7. Reliability and Failure Handling

The system accounts for unreliable external API behavior.

Key measures include:

- Bounded retries with exponential backoff.
- Respect for TMS rate limits and Retry-After responses.
- Pagination for NDR discovery.
- Idempotency keys for write operations.
- Validation before shipment updates.
- No customer confirmation before successful TMS write-back.
- Logging without exposing customer PII or API credentials.

## 8. Privacy and Customer Safety

The system follows these safeguards:

- Customer phone numbers and addresses must not be sent to third-party AI services.
- API keys are stored in environment variables.
- Secrets are excluded from Git.
- Customer PII is masked in application logs.
- STOP requests trigger opt-out handling.
- Only approved recovery actions are allowed.
- No unauthorized refund, discount, or free-delivery promises are made.
- Customers who insist they never ordered the shipment are not pressured.

## 9. Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python, Flask |
| HTTP Client | Requests |
| Configuration | python-dotenv |
| Database | SQLite |
| Testing | Pytest |
| Frontend | HTML, CSS, JavaScript |
| Integration | External TMS REST API |
| Version Control | Git and GitHub |

## 10. Deployment and Configuration

The application is designed to run locally during development and can be deployed to a suitable hosting platform.

Configuration is managed through environment variables:

- `SECRET_KEY`
- `TMS_BASE_URL`
- `TMS_API_KEY`
- `ENABLE_EVAL_ENDPOINTS`
- `DATABASE_PATH`

The `.env` file must never be committed to the public repository. The `.env.example` file provides safe configuration placeholders.

## 11. Implementation Status

This document describes the intended system architecture. Components will be implemented and validated incrementally.

Only functionality verified through implementation and testing will be described as complete in the project README and final submission.

---

**Project:** Dellivery NDR Rescue
**Purpose:** Reduce failed deliveries and RTO through customer engagement and reliable TMS recovery workflows.

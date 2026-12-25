# Dellivery NDR Rescue - System Architecture

## 1. Project Overview

Dellivery NDR Rescue is a multilingual delivery recovery platform designed to help reduce failed delivery attempts and Return-to-Origin (RTO) shipments.

The system connects to a Transport Management System (TMS), identifies open Non-Delivery Reports (NDRs), communicates with customers in their preferred language, collects delivery preferences, and writes confirmed recovery actions back to the TMS.

An operations dashboard allows support operators to review conversations and take over when human intervention is required.

The application is built with Python and Flask. It uses PostgreSQL in production and SQLite for local development and automated tests.

## 2. High-Level Architecture

The main components are:

1. Evaluation API - Starts and processes customer conversations.
2. TMS Client - Communicates with the delivery management sandbox.
3. Conversation Agent - Handles multilingual, rule-based conversations.
4. Database Layer - Persists shipments, conversations, messages, credentials, and timeline events.
5. Operations Dashboard - Displays conversations, metrics, and human takeover controls.

### Request Flow

    Evaluation API
          |
          v
    TMS Client
          |
          v
    Open NDR and Shipment Data
          |
          v
    Conversation Agent
          |
          v
    Customer Response
          |
          v
    Validation and Recovery Action
          |
          v
    TMS Writeback
          |
          v
    Database and Shipment Timeline
          |
          v
    Operations Dashboard

## 3. Technology Stack

| Component | Technology |
|-----------|------------|
| Backend | Python, Flask |
| Conversation handling | Rule-based Python agent |
| TMS integration | Requests |
| Production database | Neon PostgreSQL |
| Local and test database | SQLite |
| Credential encryption | Fernet encryption |
| Automated tests | Pytest |
| Production hosting | Vercel |
| Source control | Git and GitHub |

The conversation agent does not depend on a third-party LLM.

## 4. TMS Integration

The TMS client is implemented in:

    app/services/tms_client.py

It communicates with the delivery management sandbox using authenticated HTTP requests.

Sandbox base URL:

    https://d2fx6o52qv8n2b.cloudfront.net

### Supported Operations

- Retrieve open NDR records.
- Retrieve shipment details.
- Check PIN code serviceability.
- Schedule a delivery reattempt.
- Update a delivery address.
- Switch a shipment to prepaid.
- Register customer opt-out.
- Confirm Return-to-Origin where supported by the client.

### Reliability Measures

The TMS client implements:

- Pagination with a maximum of 50 records per page.
- A shared in-process rate limiter.
- Bounded retries for rate-limit and server errors.
- Exponential backoff and Retry-After handling.
- Request timeouts.
- Idempotency keys for write operations.

The evaluation API searches open NDR records across available pages to find the requested AWB.

It also retrieves shipment details before starting the conversation.

## 5. Conversation Agent

The conversation agent is implemented in:

    app/agents/conversation_agent.py

It uses deterministic, rule-based logic to interpret customer replies and manage conversation states.

### Supported Languages

- English
- Hindi
- Hinglish
- Tamil

Unsupported language preferences fall back to English.

### Supported NDR Reasons

- CUSTOMER_NOT_REACHABLE
- ADDRESS_ISSUE
- FUTURE_DELIVERY_REQUESTED
- CUSTOMER_REFUSED
- COD_NOT_READY

### Recovery Flows

**Delivery reattempt**

The agent collects a preferred date and delivery slot.

The API validates the date using Indian Standard Time. The permitted date range is today through three days ahead, excluding Sunday.

Supported slots are morning, afternoon, and evening.

**Address correction**

The agent collects:

- House or street address
- Landmark
- City
- Six-digit PIN code

The API validates the collected fields and checks PIN code validity and serviceability through the TMS before updating the shipment address.

**Prepaid preference**

The agent requires explicit customer confirmation before requesting a prepaid mode update through the TMS.

**Customer opt-out**

STOP and supported opt-out phrases trigger the TMS opt-out operation.

**Human intervention**

Cases requiring human verification or assistance can be transferred to a human operator.

The agent state is persisted so that conversation progress can be restored between requests.

## 6. Evaluation API

The evaluation routes are implemented in:

    app/routes/eval.py

The endpoints are enabled through:

    ENABLE_EVAL_ENDPOINTS=true

### Start a Conversation

    POST /api/eval/conversations

Request:

    {
      "awb": "SHIPMENT_AWB",
      "tms_api_key": "TMS_API_KEY"
    }

The endpoint:

1. Validates the AWB and TMS API key.
2. Searches for the matching open NDR.
3. Retrieves shipment details.
4. Determines the customer's preferred language and NDR reason.
5. Creates a conversation.
6. Stores the TMS credential encrypted in the database.
7. Generates and stores the opening agent message.
8. Records a shipment timeline event.

Successful response:

    {
      "conversation_id": "CONVERSATION_ID",
      "messages": [
        {
          "text": "Opening customer message"
        }
      ]
    }

### Process a Customer Reply

    POST /api/eval/conversations/{conversation_id}/messages

Request:

    {
      "text": "Customer reply"
    }

The endpoint:

1. Loads the conversation and saved agent state.
2. Retrieves the associated TMS client.
3. Restores the client using the encrypted database credential when necessary.
4. Processes the customer's reply.
5. Validates any requested recovery action.
6. Performs the required TMS writeback.
7. Persists messages and updated agent state.
8. Returns the agent response.

Required TMS operations are performed before the corresponding conversation messages are persisted and returned.

If a conversation has been taken over by a human operator, customer messages are stored without generating an AI response.

## 7. Database Design

Database operations are implemented in:

    app/models/database.py
    app/models/repository.py

Production uses Neon PostgreSQL.

Local development and automated tests use SQLite.

The database stores the following information:

- Shipments
- Conversations
- Customer and agent messages
- Conversation and agent state
- Shipment timeline events
- Encrypted conversation-specific TMS credentials

The repository layer provides the database operations used by the API and operations dashboard.

TMS credentials are encrypted before being stored. The application uses a configured Fernet encryption key for this purpose.

## 8. Operations Dashboard

The operations dashboard is available at:

    /ops

Its implementation consists of:

    app/routes/ops.py
    app/templates/ops.html

### Dashboard Features

**Conversation metrics**

- Total conversations
- Active conversations
- Rescued conversations
- Human takeovers

The rescued conversation metric counts conversations with one of these recorded outcomes:

- reattempt
- address_update
- prepaid

This is an operational outcome metric and does not independently confirm successful physical delivery.

**Conversation management**

- List customer conversations.
- Search by AWB or conversation ID.
- Filter by active or closed status.
- View shipment and conversation details.
- View message history.

**Human takeover**

An operator can take over an active conversation.

The application records the takeover and adds an operator message to the conversation history.

Closed conversations cannot be taken over.

After takeover, the evaluation message endpoint stores incoming customer messages without generating agent replies.

## 9. Security and Reliability

The application includes the following safeguards:

- Evaluation endpoints can be disabled through configuration.
- TMS credentials are encrypted before database storage.
- Customer messages are validated before processing.
- Address fields and PIN codes are validated before address updates.
- PIN code serviceability is checked through the TMS.
- Reattempt dates and delivery slots are validated.
- Prepaid changes require explicit customer confirmation.
- TMS write operations use idempotency keys.
- TMS requests use bounded retries and timeouts.
- Exceptions are logged without including exception messages or request payloads.

The application does not use customer phone numbers as prompts to an external LLM.

## 10. Deployment and Configuration

The production application is deployed on Vercel.

Production database:

    Neon PostgreSQL

Customer chat:

    https://dellivery-ndr-rescue-app-drab.vercel.app/chat

Operations dashboard:

    https://dellivery-ndr-rescue-app-drab.vercel.app/ops

Health endpoint:

    /health

Operations dashboard:

    /ops

### Environment Variables

| Variable | Purpose |
|----------|---------|
| SECRET_KEY | Flask application secret |
| DATABASE_URL | PostgreSQL connection string |
| DATABASE_PATH | Local SQLite database path |
| TMS_BASE_URL | TMS sandbox base URL |
| TMS_API_KEY | Optional default TMS API credential |
| TMS_CREDENTIAL_ENCRYPTION_KEY | Fernet encryption key |
| ENABLE_EVAL_ENDPOINTS | Enables or disables evaluation endpoints |

Production secrets are configured through the Vercel environment settings.

Local secrets are stored in the ignored `.env` file and must not be committed to GitHub.

## 11. Testing

Automated tests are implemented with Pytest.

The test suite covers the core application components, including:

- Database repository operations
- Conversation agent behavior
- TMS client requests and error handling
- API and integration behavior

The project test suite has passed:

    80 passed

## 12. Current Implementation Scope

The current implementation includes:

- TMS open-NDR discovery through the evaluation API.
- Multilingual rule-based customer conversations.
- Delivery reattempt scheduling.
- Address correction with PIN code serviceability checks.
- Prepaid preference handling.
- Customer opt-out handling.
- Human takeover.
- Shipment timeline recording.
- PostgreSQL production persistence.
- Encrypted TMS credential storage.
- Operations dashboard and basic metrics.

The project does not currently implement a background NDR polling service, an automated reminder scheduler, a complete 300-conversation evaluation harness, or confirmed physical delivery outcome tracking.

These are outside the currently verified implementation.

## 13. Project Structure

    Dellivery-NDR-Rescue/
    |
    |-- app/
    |   |-- agents/
    |   |   |-- conversation_agent.py
    |   |
    |   |-- models/
    |   |   |-- database.py
    |   |   |-- repository.py
    |   |
    |   |-- routes/
    |   |   |-- eval.py
    |   |   |-- ops.py
    |   |
    |   |-- services/
    |   |   |-- tms_client.py
    |   |
    |   |-- templates/
    |       |-- ops.html
    |
    |-- docs/
    |   |-- discovery.md
    |
    |-- tests/
    |
    |-- .env.example
    |-- .gitignore
    |-- README.md
    |-- ARCHITECTURE.md
    |-- requirements.txt
    |-- wsgi.py

## 14. Conclusion

Dellivery NDR Rescue provides an integrated workflow for handling failed delivery attempts through multilingual customer engagement, validated recovery workflows, TMS integration, and an operations dashboard.

The architecture focuses on reliable communication with the TMS, persistence of conversation state, safe handling of customer preferences, and human intervention when required.
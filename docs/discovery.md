# Dellivery NDR Rescue – Discovery Note

## 1. Problem Statement
Failed delivery attempts create Non-Delivery Reports (NDRs). Currently, operations teams manually contact customers using spreadsheets and phone calls. Delayed communication reduces customer reach and increases Return to Origin (RTO) costs.

Dellivery NDR Rescue automates customer conversations over WhatsApp, helps resolve delivery issues, and writes confirmed outcomes back to the Transport Management System (TMS).

## 2. Users
- **Customers:** Need an easy way to reschedule delivery, correct an address, or change COD to prepaid.
- **Operations agents:** Need visibility into failed deliveries, conversation history, and human takeover.
- **Delivery operations managers:** Need measurable improvements in delivery rescue and reduced RTO.

## 3. Current Process
1. Courier attempts delivery and reports a failure.
2. TMS records an NDR.
3. Operations staff manually review spreadsheets and call customers.
4. Customers may be unreachable or contacted too late.
5. Delivery outcomes are manually updated in the TMS.

## 4. Proposed Solution
- Poll TMS for open NDR records.
- Start a WhatsApp conversation in the customer's preferred language.
- Identify the delivery issue and collect a structured resolution.
- Validate corrected pincodes before address updates.
- Confirm customer consent before any TMS write-back.
- Record the outcome and maintain a shipment-level timeline.
- Provide an operations console with human takeover.

## 5. Success Metrics
- Contact every eligible NDR within 30 minutes.
- Reduce RTO rate from 31% to below 24%.
- Achieve more than 70% reattempt success.
- Keep median resolution time below 2 hours.
- Target AI and messaging cost below ₹10 per rescued shipment.

## 6. Scope
- NDR polling and pagination.
- TMS API integration with retries and idempotent writes.
- English, Hindi, Hinglish, and Tamil conversations.
- Reattempt scheduling, address correction, prepaid conversion, RTO confirmation, and opt-out.
- One reminder for customers who do not reply.
- Operations dashboard, conversation history, and human takeover.
- Evaluation using 300 sample conversations.

## 7. Out of Scope
- Refunds, discounts, or free-delivery promises.
- Unapproved delivery commitments.
- Automatic address changes without customer confirmation.
- Multiple reminders after no response.
- Sending customer PII to third-party LLM services.

## 8. Risks and Mitigations
- **TMS downtime:** Use bounded retries, exponential backoff, and rate limiting.
- **Duplicate write-backs:** Use stable idempotency keys.
- **Incorrect address:** Require house number, landmark, and pincode validation.
- **Privacy exposure:** Mask PII in logs and exclude customer identifiers from LLM prompts.
- **Customer opt-out:** Process STOP immediately and call the TMS opt-out endpoint.
- **Customer disputes:** Escalate to human operations when necessary.

## 9. Operational Constraints
- TMS limit: 30 requests per minute per API key.
- Maximum NDR pagination size: 50 records.
- Reattempt dates: today through three days ahead, excluding Sundays.
- Available delivery slots: morning, afternoon, and evening.
- Webhooks may drop events; periodic TMS polling is required.

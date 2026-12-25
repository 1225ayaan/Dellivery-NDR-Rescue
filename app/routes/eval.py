
import logging
import re
from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request

from app.agents.conversation_agent import ConversationAgent
from app.models.repository import (
    add_timeline_event,
    create_conversation,
    get_active_conversation_by_awb,
    get_conversation,
    get_conversation_credential,
    load_agent_state,
    save_agent_state,
    save_conversation_credential,
    save_message,
    save_shipment,
    update_conversation,
)
from app.services.tms_client import TMSClient


logger = logging.getLogger(__name__)

eval_bp = Blueprint("eval", __name__)

# In-memory client cache. Credentials are also stored encrypted in the database.
conversation_clients = {}

# India Standard Time (UTC+05:30).
IST = timezone(timedelta(hours=5, minutes=30))


def error_response(message, status_code):
    return jsonify({"error": message}), status_code


def extract_conversation_id(conversation):
    if isinstance(conversation, dict):
        return conversation.get("id") or conversation.get("conversation_id")

    return conversation


def find_open_ndr(client, awb):
    """Search open NDR records across available pages."""

    page = 1
    max_pages = 100

    while page <= max_pages:
        response = client.get_ndrs(
            status="open",
            page=page,
            per_page=50,
        )

        records = response.get("data", [])

        for record in records:
            if record.get("awb") == awb:
                return record

        next_page = response.get("next_page")

        if not next_page:
            break

        page = next_page

    return None


def validate_reattempt_date(date_value):
    """Allow today through three days ahead in IST, excluding Sunday."""

    try:
        requested_date = date.fromisoformat(date_value)
    except (TypeError, ValueError):
        return False

    today = datetime.now(IST).date()
    latest_date = today + timedelta(days=3)

    if requested_date < today or requested_date > latest_date:
        return False

    if requested_date.weekday() == 6:
        return False

    return True


def valid_address_data(data):
    """Check that all required address fields are present."""

    if not isinstance(data, dict):
        return False

    required = ("line1", "landmark", "city", "pincode")

    if not all(
        isinstance(data.get(field), str)
        and data[field].strip()
        for field in required
    ):
        return False

    return bool(re.fullmatch(r"\d{6}", data["pincode"].strip()))


def start_eval_conversation():
    if not current_app.config.get("ENABLE_EVAL_ENDPOINTS", False):
        return error_response("Evaluation endpoints are disabled.", 404)

    payload = request.get_json(silent=True) or {}

    awb = payload.get("awb")
    api_key = payload.get("tms_api_key")

    if not isinstance(awb, str) or not awb.strip():
        return error_response("A valid AWB is required.", 400)

    if not isinstance(api_key, str) or not api_key.strip():
        return error_response("A TMS API key is required.", 400)

    awb = awb.strip()
    api_key = api_key.strip()

    client = TMSClient(api_key=api_key)

    if not client.is_configured():
        return error_response("TMS client is not configured.", 400)

    try:
        ndr = find_open_ndr(client, awb)

        if not ndr:
            return error_response("Open NDR not found.", 404)

        client.get_shipment(awb)

        # Reuse an existing active conversation for this AWB.
        existing_conversation = get_active_conversation_by_awb(awb)

        if existing_conversation:
            existing_id = extract_conversation_id(
                existing_conversation
            )

            if not existing_id:
                raise RuntimeError(
                    "Existing conversation ID could not be retrieved."
                )

            conversation_clients[str(existing_id)] = client

            return jsonify({
                "conversation_id": existing_id,
                "messages": [],
                "existing": True,
                "message": "An active conversation already exists.",
            }), 200

        customer = ndr.get("customer") or {}
        reason_code = ndr.get("reason_code")

        language = customer.get("preferred_language", "en")

        if language not in ConversationAgent.SUPPORTED_LANGUAGES:
            language = "en"

        save_shipment(
            awb=awb,
            brand=ndr.get("brand"),
            reason_code=reason_code,
            attempted_at=ndr.get("attempted_at"),
        )

        conversation = create_conversation(
            awb=awb,
            language=language,
        )

        conversation_id = extract_conversation_id(conversation)

        if not conversation_id:
            raise RuntimeError("Conversation could not be created.")

        # Persist the TMS credential encrypted, not as plaintext.
        save_conversation_credential(
            conversation_id,
            api_key,
        )

        customer_address = customer.get("address") or ndr.get("address") or {}
        city = customer_address.get("city") if isinstance(customer_address, dict) else None
        agent = ConversationAgent(language=language, city=city)
        opening = agent.start_conversation(reason_code)

        save_message(
            conversation_id,
            "agent",
            opening["text"],
        )

        save_agent_state(
            conversation_id,
            agent.to_state(),
        )

        add_timeline_event(
            awb,
            "conversation_started",
            "NDR conversation started.",
        )

        conversation_clients[str(conversation_id)] = client

        return jsonify({
            "conversation_id": conversation_id,
            "messages": [{"text": opening["text"]}],
        }), 201

    except Exception:
        logger.exception("Unable to start evaluation conversation.")

        return error_response(
            "Unable to start the conversation. Please retry.",
            502,
        )


@eval_bp.post("/api/eval/conversations")
def start_eval_conversation_route():
    return start_eval_conversation()


@eval_bp.post("/api/eval/conversations/<conversation_id>/messages")
def send_eval_message(conversation_id):
    if not current_app.config.get("ENABLE_EVAL_ENDPOINTS", False):
        return error_response("Evaluation endpoints are disabled.", 404)

    payload = request.get_json(silent=True) or {}
    customer_text = payload.get("text")

    if not isinstance(customer_text, str) or not customer_text.strip():
        return error_response("A valid message is required.", 400)

    customer_text = customer_text.strip()

    try:
        conversation = get_conversation(conversation_id)

        if not conversation:
            return error_response("Conversation not found.", 404)

        # Opted-out customers must never receive automated messages.
        if conversation.get("status") == "opted_out":
            save_message(
                conversation_id,
                "customer",
                customer_text,
            )

            return jsonify({
                "messages": [],
                "opted_out": True,
                "message": "This customer has opted out of delivery messages.",
            }), 200

        # Human takeover: store customer messages without AI replies.
        if (
            conversation.get("human_takeover")
            or conversation.get("status") == "human_takeover"
        ):
            save_message(
                conversation_id,
                "customer",
                customer_text,
            )

            return jsonify({
                "messages": [],
                "human_takeover": True,
                "message": (
                    "Your conversation is being handled by our support team."
                ),
            }), 200

        client = conversation_clients.get(str(conversation_id))

        # Recover the client using the encrypted database credential
        # when this request reaches a different server instance.
        if client is None:
            stored_api_key = get_conversation_credential(conversation_id)

            if stored_api_key:
                client = TMSClient(api_key=stored_api_key)
                conversation_clients[str(conversation_id)] = client
            else:
                client = TMSClient()

        if not client.is_configured():
            return error_response(
                "TMS connection is unavailable for this conversation.",
                503,
            )

        awb = conversation.get("awb")
        language = conversation.get("language", "en")

        agent = ConversationAgent(language=language)
        agent.restore_state(
            load_agent_state(conversation_id) or {}
        )

        result = agent.handle_customer_reply(customer_text)

        action = result.get("action")
        data = result.get("data") or {}
        reply = result.get("reply", "")

        # STOP: immediately register customer opt-out.
        if action == "opt_out" and result.get("requires_writeback"):
            client.opt_out(
                awb,
                idempotency_key=f"opt-out-{conversation_id}",
            )

            add_timeline_event(
                awb,
                "opt_out",
                "Customer opted out of delivery messages.",
            )

        # Prepaid: only after explicit customer confirmation.
        elif (
            action == "prepaid_confirmed"
            and result.get("requires_writeback")
        ):
            client.switch_to_prepaid(
                awb,
                idempotency_key=f"prepaid-{conversation_id}",
            )

            add_timeline_event(
                awb,
                "payment_mode_updated",
                "Customer confirmed prepaid payment mode.",
            )

            update_conversation(
                conversation_id,
                outcome="prepaid",
                resolved_at=datetime.now(timezone.utc).isoformat(),
            )

        # RTO: only after explicit customer confirmation.
        elif action == "refusal_confirmed":
            client.confirm_rto(
                awb,
                "customer_refused",
                idempotency_key=f"rto-{conversation_id}",
            )

            add_timeline_event(
                awb,
                "rto_confirmed",
                "Customer confirmed order cancellation.",
            )

            update_conversation(
                conversation_id,
                outcome="rto",
                resolved_at=datetime.now(timezone.utc).isoformat(),
            )

        # Address correction: validate the complete address and PIN.
        elif action == "address_details_received":
            if not valid_address_data(data):
                agent.pending_action = "collect_address"
                reply = agent._reply("invalid_address")

            else:
                pincode = data["pincode"].strip()

                pincode_result = client.check_pincode(pincode)

                if (
                    pincode_result.get("valid") is not True
                    or pincode_result.get("serviceable") is not True
                ):
                    agent.pending_action = "collect_address"
                    agent.collected_data.pop("pincode", None)
                    reply = agent._reply("invalid_address")

                else:
                    client.update_address(
                        awb=awb,
                        line1=data["line1"].strip(),
                        landmark=data["landmark"].strip(),
                        city=data["city"].strip(),
                        pincode=pincode,
                        idempotency_key=f"address-{conversation_id}",
                    )

                    add_timeline_event(
                        awb,
                        "address_updated",
                        "Customer address updated after PIN verification.",
                    )

                    update_conversation(
                        conversation_id,
                        outcome="address_update",
                        resolved_at=datetime.now(timezone.utc).isoformat(),
                    )

        # Reattempt: validate date and slot before TMS writeback.
        elif action == "reattempt_details_received":
            requested_date = data.get("date")
            slot = data.get("slot")

            if (
                not validate_reattempt_date(requested_date)
                or slot not in {"morning", "afternoon", "evening"}
            ):
                agent.pending_action = "collect_reattempt"
                reply = agent._reply("invalid_reattempt")

            else:
                client.schedule_reattempt(
                    awb=awb,
                    date=requested_date,
                    slot=slot,
                    note="Customer confirmed delivery reattempt.",
                    idempotency_key=f"reattempt-{conversation_id}",
                )

                add_timeline_event(
                    awb,
                    "reattempt_scheduled",
                    f"Delivery reattempt scheduled for {requested_date}, {slot}.",
                )

                update_conversation(
                    conversation_id,
                    outcome="reattempt",
                    resolved_at=datetime.now(timezone.utc).isoformat(),
                )

                reply = (
                    f"Your delivery reattempt has been successfully "
                    f"scheduled for {requested_date} in the {slot} slot."
                )

        # Persist messages only after required TMS operations succeed.
        save_message(
            conversation_id,
            "customer",
            customer_text,
        )

        if reply:
            save_message(
                conversation_id,
                "agent",
                reply,
            )

        save_agent_state(
            conversation_id,
            agent.to_state(),
        )

        if result.get("requires_human"):
            update_conversation(
                conversation_id,
                status="human_takeover",
                human_takeover=True,
            )

        if result.get("status") == "opted_out":
            update_conversation(
                conversation_id,
                status="opted_out",
            )

        return jsonify({
            "messages": [{"text": reply}] if reply else []
        }), 200

    except Exception:
        logger.exception(
            "Unable to process evaluation message."
        )

        return error_response(
            "Unable to process the message. Please retry.",
            502,
        )

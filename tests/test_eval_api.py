
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app import create_app
from app.routes import eval as eval_routes


class FakeTMSClient:
    def __init__(self, api_key=None):
        self.api_key = api_key
        self.address_updates = []
        self.reattempts = []
        self.prepaid_updates = []
        self.opt_outs = []
        self.rto_updates = []
        self.pincode_result = {
            "pincode": "411001",
            "valid": True,
            "serviceable": True,
        }

    def is_configured(self):
        return bool(self.api_key)

    def get_ndrs(self, status="open", page=1, per_page=50):
        return {
            "data": [
                {
                    "awb": "TEST-AWB-001",
                    "reason_code": "CUSTOMER_NOT_REACHABLE",
                    "brand": "Test Brand",
                    "customer": {
                        "preferred_language": "en",
                    },
                    "address": {
                        "city": "Pune",
                        "line1": "Test Address",
                        "pincode": "411001",
                    },
                }
            ],
            "next_page": None,
        }

    def get_shipment(self, awb):
        return {
            "awb": awb,
            "status": "ndr",
            "payment_mode": "cod",
        }

    def check_pincode(self, pincode):
        result = dict(self.pincode_result)
        result["pincode"] = pincode
        return result

    def update_address(
        self,
        awb,
        line1,
        landmark,
        city,
        pincode,
        idempotency_key,
    ):
        self.address_updates.append({
            "awb": awb,
            "line1": line1,
            "landmark": landmark,
            "city": city,
            "pincode": pincode,
            "idempotency_key": idempotency_key,
        })
        return {"status": "success"}

    def schedule_reattempt(
        self,
        awb,
        date,
        slot,
        note,
        idempotency_key,
    ):
        self.reattempts.append({
            "awb": awb,
            "date": date,
            "slot": slot,
            "note": note,
            "idempotency_key": idempotency_key,
        })
        return {"status": "success"}

    def switch_to_prepaid(self, awb, idempotency_key):
        self.prepaid_updates.append(awb)
        return {"status": "success"}

    def opt_out(self, awb, idempotency_key):
        self.opt_outs.append(awb)
        return {"status": "success"}

    def confirm_rto(self, awb, reason, idempotency_key):
        self.rto_updates.append({
            "awb": awb,
            "reason": reason,
            "idempotency_key": idempotency_key,
        })
        return {"status": "success"}


@pytest.fixture
def client(monkeypatch, tmp_path):
    from app.models import database

    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        str(tmp_path / "test.db"),
    )

    database.init_db()

    monkeypatch.setattr(
        eval_routes,
        "TMSClient",
        FakeTMSClient,
    )

    eval_routes.conversation_clients.clear()

    app = create_app()
    app.config["TESTING"] = True

    return app.test_client()


def start_conversation(client):
    return client.post(
        "/api/eval/conversations",
        json={
            "awb": "TEST-AWB-001",
            "tms_api_key": "fake-test-key",
        },
    )


def send_message(client, conversation_id, message):
    return client.post(
        f"/api/eval/conversations/{conversation_id}/messages",
        json={"text": message},
    )


def get_tms_client(conversation_id):
    return eval_routes.conversation_clients[str(conversation_id)]


def test_start_conversation_success(client):
    response = start_conversation(client)

    assert response.status_code == 201

    data = response.get_json()

    assert data["conversation_id"]
    assert len(data["messages"]) == 1
    assert data["messages"][0]["text"]


def test_start_conversation_reuses_existing_active_conversation(client):
    first_response = start_conversation(client)

    assert first_response.status_code == 201
    first_id = first_response.get_json()["conversation_id"]

    second_response = start_conversation(client)

    assert second_response.status_code == 200

    second_data = second_response.get_json()

    assert second_data["existing"] is True
    assert second_data["conversation_id"] == first_id
    assert second_data["messages"] == []


def test_start_conversation_requires_awb(client):
    response = client.post(
        "/api/eval/conversations",
        json={"tms_api_key": "fake-test-key"},
    )

    assert response.status_code == 400


def test_start_conversation_requires_api_key(client):
    response = client.post(
        "/api/eval/conversations",
        json={"awb": "TEST-AWB-001"},
    )

    assert response.status_code == 400


def test_customer_message_success(client):
    start_response = start_conversation(client)
    conversation_id = start_response.get_json()["conversation_id"]

    response = send_message(client, conversation_id, "Hello")

    assert response.status_code == 200
    assert "messages" in response.get_json()


def test_customer_message_rejects_empty_text(client):
    response = client.post(
        "/api/eval/conversations/test-id/messages",
        json={"text": ""},
    )

    assert response.status_code == 400


def test_customer_message_rejects_unknown_conversation(client):
    response = send_message(client, "unknown-id", "Hello")

    assert response.status_code == 404


def test_address_request_collects_details_without_early_writeback(client):
    from app.models import repository

    start_response = start_conversation(client)
    conversation_id = start_response.get_json()["conversation_id"]
    tms = get_tms_client(conversation_id)

    first = send_message(
        client,
        conversation_id,
        "Please update my address",
    )

    assert first.status_code == 200
    assert tms.address_updates == []

    second = send_message(
        client,
        conversation_id,
        "House: 22 MG Road, Landmark: Near School, "
        "City: Pune, PIN: 411001",
    )

    assert second.status_code == 200
    assert len(tms.address_updates) == 1
    assert tms.address_updates[0]["pincode"] == "411001"

    conversation = repository.get_conversation(conversation_id)

    assert conversation["outcome"] == "address_update"
    assert conversation["resolved_at"] is not None


def test_unserviceable_pincode_blocks_address_writeback(client):
    start_response = start_conversation(client)
    conversation_id = start_response.get_json()["conversation_id"]
    tms = get_tms_client(conversation_id)

    tms.pincode_result["serviceable"] = False

    send_message(
        client,
        conversation_id,
        "Please update my address",
    )

    response = send_message(
        client,
        conversation_id,
        "House: 22 MG Road, Landmark: Near School, "
        "City: Pune, PIN: 411001",
    )

    assert response.status_code == 200
    assert tms.address_updates == []


def test_invalid_pincode_blocks_address_writeback(client):
    start_response = start_conversation(client)
    conversation_id = start_response.get_json()["conversation_id"]
    tms = get_tms_client(conversation_id)

    tms.pincode_result["valid"] = False

    send_message(
        client,
        conversation_id,
        "Please update my address",
    )

    response = send_message(
        client,
        conversation_id,
        "House: 22 MG Road, Landmark: Near School, "
        "City: Pune, PIN: 411001",
    )

    assert response.status_code == 200
    assert tms.address_updates == []


def test_reattempt_details_trigger_tms_writeback(client):
    from app.models import repository

    start_response = start_conversation(client)
    conversation_id = start_response.get_json()["conversation_id"]
    tms = get_tms_client(conversation_id)

    send_message(
        client,
        conversation_id,
        "Please deliver tomorrow",
    )

    requested_date = (
        datetime.now(ZoneInfo("Asia/Kolkata")).date()
        + timedelta(days=1)
    ).isoformat()

    response = send_message(
        client,
        conversation_id,
        f"Date: {requested_date}, Slot: morning",
    )

    assert response.status_code == 200
    assert len(tms.reattempts) == 1
    assert tms.reattempts[0]["date"] == requested_date
    assert tms.reattempts[0]["slot"] == "morning"

    conversation = repository.get_conversation(conversation_id)

    assert conversation["outcome"] == "reattempt"
    assert conversation["resolved_at"] is not None


def test_prepaid_confirmation_triggers_tms_writeback(client):
    from app.models import repository

    start_response = start_conversation(client)
    conversation_id = start_response.get_json()["conversation_id"]
    tms = get_tms_client(conversation_id)

    send_message(client, conversation_id, "I want to pay online")

    response = send_message(client, conversation_id, "Yes")

    assert response.status_code == 200
    assert tms.prepaid_updates == ["TEST-AWB-001"]

    conversation = repository.get_conversation(conversation_id)

    assert conversation["outcome"] == "prepaid"
    assert conversation["resolved_at"] is not None


def test_stop_triggers_opt_out_writeback(client):
    start_response = start_conversation(client)
    conversation_id = start_response.get_json()["conversation_id"]
    tms = get_tms_client(conversation_id)

    response = send_message(client, conversation_id, "STOP")

    assert response.status_code == 200
    assert tms.opt_outs == ["TEST-AWB-001"]


def test_opted_out_customer_receives_no_automated_reply(client):
    from app.models import repository

    start_response = start_conversation(client)
    conversation_id = start_response.get_json()["conversation_id"]
    tms = get_tms_client(conversation_id)

    stop_response = send_message(client, conversation_id, "STOP")

    assert stop_response.status_code == 200
    assert tms.opt_outs == ["TEST-AWB-001"]

    response = send_message(
        client,
        conversation_id,
        "I want to reschedule my delivery",
    )

    assert response.status_code == 200
    assert response.get_json()["messages"] == []
    assert response.get_json()["opted_out"] is True
    assert tms.opt_outs == ["TEST-AWB-001"]

    conversation = repository.get_conversation(conversation_id)
    assert conversation["status"] == "opted_out"


def test_human_takeover_stops_automated_replies(client):
    from app.models import repository

    start_response = start_conversation(client)
    conversation_id = start_response.get_json()["conversation_id"]

    repository.update_conversation(
        conversation_id,
        human_takeover=1,
    )

    response = send_message(
        client,
        conversation_id,
        "Please deliver my package tomorrow.",
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["messages"] == []
    assert data["human_takeover"] is True

    messages = repository.get_messages(conversation_id)

    assert any(
        message["sender"] == "customer"
        and message["message"] == "Please deliver my package tomorrow."
        for message in messages
    )

    assert not any(
        message["sender"] == "agent"
        and message["message"] == "Please deliver my package tomorrow."
        for message in messages
    )


def test_confirmed_refusal_triggers_rto_writeback(client):
    from app.models import repository

    start_response = start_conversation(client)
    conversation_id = start_response.get_json()["conversation_id"]
    tms = get_tms_client(conversation_id)

    first = send_message(
        client,
        conversation_id,
        "Cancel my order",
    )

    assert first.status_code == 200
    assert tms.rto_updates == []

    response = send_message(
        client,
        conversation_id,
        "Yes",
    )

    assert response.status_code == 200
    assert len(tms.rto_updates) == 1
    assert tms.rto_updates[0]["awb"] == "TEST-AWB-001"
    assert tms.rto_updates[0]["reason"] == "customer_refused"
    assert tms.rto_updates[0]["idempotency_key"] == (
        f"rto-{conversation_id}"
    )

    conversation = repository.get_conversation(conversation_id)

    assert conversation["outcome"] == "rto"
    assert conversation["resolved_at"] is not None

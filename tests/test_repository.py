import pytest

from app.models import database
from app.models import repository


@pytest.fixture(autouse=True)
def temporary_database(tmp_path, monkeypatch):
    """Use a separate temporary database for every test."""

    db_path = tmp_path / "test.db"

    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        str(db_path),
    )

    database.init_db()


def test_save_and_get_shipment():
    shipment = repository.save_shipment(
        "TEST-001",
        "Demo Brand",
        "CUSTOMER_NOT_REACHABLE",
    )

    assert shipment["awb"] == "TEST-001"
    assert shipment["brand"] == "Demo Brand"

    retrieved = repository.get_shipment("TEST-001")

    assert retrieved["reason_code"] == "CUSTOMER_NOT_REACHABLE"


def test_save_shipment_attempted_at():
    attempted_at = "2026-12-13T10:57:03.180Z"

    shipment = repository.save_shipment(
        awb="TEST-SLA-001",
        brand="Demo Brand",
        reason_code="CUSTOMER_NOT_REACHABLE",
        attempted_at=attempted_at,
    )

    assert shipment["attempted_at"] == attempted_at

    retrieved = repository.get_shipment("TEST-SLA-001")

    assert retrieved["attempted_at"] == attempted_at


def test_contact_sla_metrics():
    repository.save_shipment(
        awb="SLA-TEST-001",
        attempted_at="2026-12-24T10:00:00+00:00",
    )

    conversation_id = repository.create_conversation(
        "SLA-TEST-001"
    )

    with repository.get_db() as connection:
        connection.execute(
            """
            UPDATE conversations
            SET created_at = ?
            WHERE id = ?
            """,
            (
                "2026-12-24T10:20:00+00:00",
                conversation_id,
            ),
        )

    metrics = repository.get_contact_sla_metrics()

    assert metrics["total_attempted"] == 1
    assert metrics["contacted_within_30_minutes"] == 1
    assert metrics["contact_sla_percentage"] == 100.0


def test_create_and_get_conversation():
    repository.save_shipment("TEST-002")

    conversation_id = repository.create_conversation(
        "TEST-002",
        "hinglish",
    )

    conversation = repository.get_conversation(conversation_id)

    assert conversation["awb"] == "TEST-002"
    assert conversation["language"] == "hinglish"
    assert conversation["status"] == "active"


def test_save_and_get_messages():
    repository.save_shipment("TEST-003")

    conversation_id = repository.create_conversation("TEST-003")

    repository.save_message(
        conversation_id,
        "customer",
        "Kal delivery kar dena",
    )

    repository.save_message(
        conversation_id,
        "agent",
        "Bilkul, kaunsa time suitable rahega?",
    )

    messages = repository.get_messages(conversation_id)

    assert len(messages) == 2
    assert messages[0]["sender"] == "customer"
    assert messages[1]["sender"] == "agent"


def test_invalid_message_sender_is_rejected():
    repository.save_shipment("TEST-004")

    conversation_id = repository.create_conversation("TEST-004")

    with pytest.raises(ValueError):
        repository.save_message(
            conversation_id,
            "unknown",
            "Test message",
        )


def test_shipment_timeline():
    repository.save_shipment("TEST-005")

    repository.add_timeline_event(
        "TEST-005",
        "conversation_started",
        "Conversation created",
    )

    timeline = repository.get_shipment_timeline("TEST-005")

    assert len(timeline) == 1
    assert timeline[0]["event_type"] == "conversation_started"


def test_update_conversation():
    repository.save_shipment("TEST-006")

    conversation_id = repository.create_conversation("TEST-006")

    updated = repository.update_conversation(
        conversation_id,
        human_takeover=1,
        outcome="reattempt",
    )

    assert updated["human_takeover"] == 1
    assert updated["outcome"] == "reattempt"


def test_unsupported_conversation_field_is_rejected():
    repository.save_shipment("TEST-007")

    conversation_id = repository.create_conversation("TEST-007")

    with pytest.raises(ValueError):
        repository.update_conversation(
            conversation_id,
            awb="ANOTHER-AWB",
        )


def test_dashboard_lists_conversations():
    repository.save_shipment(
        "DASH-001",
        "Demo Brand",
        "CUSTOMER_NOT_REACHABLE",
    )

    conversation_id = repository.create_conversation(
        "DASH-001",
        "hinglish",
    )

    repository.save_message(
        conversation_id,
        "customer",
        "Please deliver tomorrow",
    )

    conversations = repository.get_dashboard_conversations()

    assert len(conversations) == 1
    assert conversations[0]["awb"] == "DASH-001"
    assert conversations[0]["brand"] == "Demo Brand"
    assert conversations[0]["language"] == "hinglish"
    assert conversations[0]["last_message"] == "Please deliver tomorrow"


def test_dashboard_filters_conversations():
    repository.save_shipment("DASH-002")
    repository.save_shipment("DASH-003")

    first_id = repository.create_conversation("DASH-002")
    repository.create_conversation("DASH-003")

    repository.update_conversation(
        first_id,
        status="closed",
    )

    closed = repository.get_dashboard_conversations(
        status="closed",
    )

    searched = repository.get_dashboard_conversations(
        search="DASH-003",
    )

    assert len(closed) == 1
    assert closed[0]["awb"] == "DASH-002"

    assert len(searched) == 1
    assert searched[0]["awb"] == "DASH-003"


def test_dashboard_metrics():
    repository.save_shipment("DASH-004")
    repository.save_shipment("DASH-005")
    repository.save_shipment("DASH-006")

    first_id = repository.create_conversation("DASH-004")
    second_id = repository.create_conversation("DASH-005")
    third_id = repository.create_conversation("DASH-006")

    repository.update_conversation(
        first_id,
        outcome="reattempt",
    )

    repository.update_conversation(
        second_id,
        human_takeover=1,
        outcome="prepaid",
    )

    repository.update_conversation(
        third_id,
        outcome="delivered",
    )

    metrics = repository.get_dashboard_metrics()

    assert metrics["total_conversations"] == 3
    assert metrics["active_conversations"] == 3
    assert metrics["human_takeovers"] == 1
    assert metrics["rescued_conversations"] == 2
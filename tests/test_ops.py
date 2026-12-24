
import pytest

from app import create_app
from app.models import database, repository


@pytest.fixture
def ops_client(tmp_path, monkeypatch):
    """Create an operations client with an isolated database."""

    db_path = tmp_path / "ops_test.db"

    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        str(db_path),
    )

    database.init_db()

    app = create_app()
    app.config["TESTING"] = True

    return app.test_client()


def test_ops_dashboard_loads(ops_client):
    response = ops_client.get("/ops")

    assert response.status_code == 200
    assert b"Dellivery NDR Rescue" in response.data


def test_ops_metrics_api(ops_client):
    response = ops_client.get("/ops/api/metrics")

    assert response.status_code == 200

    data = response.get_json()

    assert data["total_conversations"] == 0
    assert data["active_conversations"] == 0
    assert data["human_takeovers"] == 0
    assert data["rescued_conversations"] == 0


def test_ops_conversation_list(ops_client):
    repository.save_shipment(
        "OPS-001",
        "Demo Brand",
        "CUSTOMER_NOT_REACHABLE",
    )

    conversation_id = repository.create_conversation(
        "OPS-001",
        "hinglish",
    )

    repository.save_message(
        conversation_id,
        "customer",
        "Please deliver tomorrow",
    )

    response = ops_client.get("/ops/api/conversations")

    assert response.status_code == 200

    data = response.get_json()

    assert data["count"] == 1
    assert data["conversations"][0]["awb"] == "OPS-001"


def test_ops_conversation_status_filter(ops_client):
    repository.save_shipment("OPS-002")

    conversation_id = repository.create_conversation("OPS-002")

    repository.update_conversation(
        conversation_id,
        status="closed",
    )

    response = ops_client.get(
        "/ops/api/conversations?status=closed"
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["count"] == 1
    assert data["conversations"][0]["status"] == "closed"


def test_ops_rejects_invalid_status_filter(ops_client):
    response = ops_client.get(
        "/ops/api/conversations?status=invalid"
    )

    assert response.status_code == 400


def test_ops_conversation_details(ops_client):
    repository.save_shipment("OPS-003")

    conversation_id = repository.create_conversation("OPS-003")

    repository.save_message(
        conversation_id,
        "customer",
        "Hello",
    )

    response = ops_client.get(
        f"/ops/api/conversations/{conversation_id}"
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["conversation"]["awb"] == "OPS-003"
    assert len(data["messages"]) == 1
    assert data["messages"][0]["message"] == "Hello"


def test_ops_unknown_conversation_returns_404(ops_client):
    response = ops_client.get(
        "/ops/api/conversations/unknown-id"
    )

    assert response.status_code == 404


def test_human_takeover_enables_manual_handling(ops_client):
    repository.save_shipment("OPS-004")

    conversation_id = repository.create_conversation("OPS-004")

    response = ops_client.post(
        f"/ops/api/conversations/{conversation_id}/takeover"
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["success"] is True
    assert data["conversation"]["human_takeover"] == 1

    messages = repository.get_messages(conversation_id)

    assert any(
        message["sender"] == "operator"
        for message in messages
    )


def test_human_takeover_unknown_conversation_returns_404(ops_client):
    response = ops_client.post(
        "/ops/api/conversations/unknown-id/takeover"
    )

    assert response.status_code == 404

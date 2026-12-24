import pytest

from unittest.mock import Mock, patch

from app.services.tms_client import TMSClient


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("TMS_API_KEY", "test-key")
    return TMSClient()


def test_client_is_configured(client):
    assert client.is_configured() is True


def test_client_is_not_configured(monkeypatch):
    monkeypatch.delenv("TMS_API_KEY", raising=False)

    client = TMSClient()

    assert client.is_configured() is False


def test_request_rejects_missing_api_key(monkeypatch):
    monkeypatch.delenv("TMS_API_KEY", raising=False)

    client = TMSClient()

    with pytest.raises(RuntimeError, match="TMS API key is not configured"):
        client.request("GET", "/v1/ndr")


@patch("app.services.tms_client.time.sleep")
def test_get_ndrs_limits_page_size(mock_sleep, client):
    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"data": []}

    client.session.request = Mock(return_value=mock_response)
    client._wait_for_rate_limit = Mock()

    result = client.get_ndrs(per_page=100)

    assert result == {"data": []}

    call_kwargs = client.session.request.call_args.kwargs

    assert call_kwargs["params"]["per_page"] == 50


@patch("app.services.tms_client.time.sleep")
def test_get_all_open_ndrs_handles_pagination(mock_sleep, client):
    client.get_ndrs = Mock(side_effect=[
        {
            "data": [{"awb": "AWB001"}],
            "next_page": 2,
        },
        {
            "data": [{"awb": "AWB002"}],
            "next_page": None,
        },
    ])

    result = client.get_all_open_ndrs()

    assert len(result) == 2
    assert result[0]["awb"] == "AWB001"
    assert result[1]["awb"] == "AWB002"

    assert client.get_ndrs.call_count == 2


def test_write_requires_idempotency_key(client):
    with pytest.raises(ValueError, match="Idempotency key is required"):
        client._write(
            "/v1/test",
            {"status": "test"},
            None,
        )


def test_reattempt_rejects_invalid_slot(client):
    with pytest.raises(ValueError, match="Invalid delivery slot"):
        client.schedule_reattempt(
            awb="AWB001",
            date="2026-12-24",
            slot="night",
            note="Customer requested delivery",
            idempotency_key="test-001",
        )


def test_reattempt_accepts_valid_slot(client):
    client._write = Mock(return_value={"status": "scheduled"})

    result = client.schedule_reattempt(
        awb="AWB001",
        date="2026-12-24",
        slot="morning",
        note="Customer requested delivery",
        idempotency_key="test-002",
    )

    assert result == {"status": "scheduled"}

    client._write.assert_called_once_with(
        "/v1/shipments/AWB001/reattempt",
        {
            "date": "2026-12-24",
            "slot": "morning",
            "note": "Customer requested delivery",
        },
        "test-002",
    )


def test_switch_to_prepaid(client):
    client._write = Mock(return_value={"status": "updated"})

    result = client.switch_to_prepaid(
        "AWB001",
        "test-003",
    )

    assert result == {"status": "updated"}

    client._write.assert_called_once_with(
        "/v1/shipments/AWB001/payment-mode",
        {"mode": "prepaid"},
        "test-003",
    )


def test_confirm_rto(client):
    client._write = Mock(return_value={"status": "confirmed"})

    result = client.confirm_rto(
        "AWB001",
        "customer_refused",
        "test-004",
    )

    assert result == {"status": "confirmed"}

    client._write.assert_called_once_with(
        "/v1/shipments/AWB001/rto",
        {"reason": "customer_refused"},
        "test-004",
    )


def test_opt_out(client):
    client._write = Mock(return_value={"status": "opted_out"})

    result = client.opt_out(
        "AWB001",
        "test-005",
    )

    assert result == {"status": "opted_out"}

    client._write.assert_called_once_with(
        "/v1/shipments/AWB001/opt-out",
        {},
        "test-005",
    )



@patch("app.services.tms_client.time.sleep")
def test_request_retries_after_server_error(mock_sleep, client):
    failed_response = Mock()
    failed_response.status_code = 500
    failed_response.headers = {}

    successful_response = Mock()
    successful_response.status_code = 200

    client._wait_for_rate_limit = Mock()
    client.session.request = Mock(
        side_effect=[failed_response, successful_response]
    )

    result = client.request("GET", "/v1/ndr")

    assert result == successful_response
    assert client.session.request.call_count == 2
    mock_sleep.assert_called_once_with(1)



def test_write_sends_idempotency_key(client):
    mock_response = Mock()
    mock_response.json.return_value = {"status": "scheduled"}

    client.request = Mock(return_value=mock_response)

    result = client._write(
        "/v1/shipments/AWB001/reattempt",
        {"date": "2026-12-24", "slot": "morning"},
        "unique-test-key-001",
    )

    assert result == {"status": "scheduled"}

    client.request.assert_called_once_with(
        "POST",
        "/v1/shipments/AWB001/reattempt",
        json={"date": "2026-12-24", "slot": "morning"},
        headers={"Idempotency-Key": "unique-test-key-001"},
    )




@patch("app.services.tms_client.time.sleep")
def test_request_respects_retry_after_for_429(mock_sleep, client):
    rate_limited_response = Mock()
    rate_limited_response.status_code = 429
    rate_limited_response.headers = {"Retry-After": "3"}

    successful_response = Mock()
    successful_response.status_code = 200

    client._wait_for_rate_limit = Mock()
    client.session.request = Mock(
        side_effect=[rate_limited_response, successful_response]
    )

    result = client.request("GET", "/v1/ndr")

    assert result == successful_response
    assert client.session.request.call_count == 2
    mock_sleep.assert_called_once_with(3.0)




@patch("app.services.tms_client.time.sleep")
@patch("app.services.tms_client.time.monotonic")
def test_rate_limiter_is_shared_between_clients(
    mock_monotonic,
    mock_sleep,
    monkeypatch,
):
    monkeypatch.setenv("TMS_API_KEY", "test-key")

    first_client = TMSClient()
    second_client = TMSClient()

    TMSClient._last_request_at = 0.0

    mock_monotonic.side_effect = [100.0, 100.5, 102.0, 102.5]

    first_client._wait_for_rate_limit()
    second_client._wait_for_rate_limit()

    mock_sleep.assert_called_once_with(0.5)

    assert first_client._rate_lock is second_client._rate_lock

def test_client_uses_provided_api_key(monkeypatch):
    monkeypatch.setenv("TMS_API_KEY", "environment-key")

    client = TMSClient(api_key="request-specific-key")

    assert client.api_key == "request-specific-key"
    assert client.is_configured() is True
    assert (
        client.session.headers["Authorization"]
        == "Bearer request-specific-key"
    )


def test_client_falls_back_to_environment_api_key(monkeypatch):
    monkeypatch.setenv("TMS_API_KEY", "environment-key")

    client = TMSClient()

    assert client.api_key == "environment-key"
    assert (
        client.session.headers["Authorization"]
        == "Bearer environment-key"
    )

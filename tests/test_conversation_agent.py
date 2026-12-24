import pytest

from app.agents.conversation_agent import ConversationAgent


@pytest.mark.parametrize(
    "language",
    ["en", "hi", "hinglish", "ta"],
)
def test_agent_supports_all_languages(language):
    agent = ConversationAgent(language)

    result = agent.start_conversation(
        "CUSTOMER_NOT_REACHABLE"
    )

    assert result["language"] == language
    assert result["reason_code"] == "CUSTOMER_NOT_REACHABLE"
    assert result["text"]


def test_unknown_language_defaults_to_english():
    agent = ConversationAgent("fr")

    result = agent.start_conversation(
        "CUSTOMER_NOT_REACHABLE"
    )

    assert result["language"] == "en"
    assert result["text"]


@pytest.mark.parametrize(
    "reason_code",
    [
        "CUSTOMER_NOT_REACHABLE",
        "ADDRESS_ISSUE",
        "FUTURE_DELIVERY_REQUESTED",
        "CUSTOMER_REFUSED",
        "COD_NOT_READY",
    ],
)
def test_agent_handles_all_ndr_reasons(reason_code):
    agent = ConversationAgent("en")

    result = agent.start_conversation(reason_code)

    assert result["reason_code"] == reason_code
    assert result["text"]


def test_unknown_reason_returns_fallback_message():
    agent = ConversationAgent("en")

    result = agent.start_conversation("UNKNOWN_REASON")

    assert result["text"]
    assert result["reason_code"] == "UNKNOWN_REASON"


def test_hinglish_customer_not_reachable_message():
    agent = ConversationAgent("hinglish")

    result = agent.start_conversation(
        "CUSTOMER_NOT_REACHABLE"
    )

    assert "Namaste" in result["text"]
    assert "delivery" in result["text"]

def test_stop_request_opts_out_immediately():
    agent = ConversationAgent("en")
    agent.start_conversation("CUSTOMER_NOT_REACHABLE")

    result = agent.handle_customer_reply("STOP")

    assert result["action"] == "opt_out"
    assert result["requires_writeback"] is True
    assert result["status"] == "opted_out"


def test_stop_closes_conversation():
    agent = ConversationAgent("en")
    agent.start_conversation("CUSTOMER_NOT_REACHABLE")

    agent.handle_customer_reply("STOP")
    result = agent.handle_customer_reply("Try again tomorrow")

    assert result["action"] == "closed"
    assert result["status"] == "closed"


def test_prepaid_requires_confirmation():
    agent = ConversationAgent("en")
    agent.start_conversation("COD_NOT_READY")

    result = agent.handle_customer_reply("I want to pay online")

    assert result["action"] == "confirm_prepaid"
    assert result["requires_writeback"] is False


def test_prepaid_confirmation_returns_structured_action():
    agent = ConversationAgent("en")
    agent.start_conversation("COD_NOT_READY")

    agent.handle_customer_reply("I want prepaid")
    result = agent.handle_customer_reply("Yes")

    assert result["action"] == "prepaid_confirmed"
    assert result["requires_writeback"] is True
    assert result["data"]["payment_mode"] == "prepaid"


def test_refusal_requires_confirmation():
    agent = ConversationAgent("en")
    agent.start_conversation("CUSTOMER_REFUSED")

    result = agent.handle_customer_reply("Cancel my order")

    assert result["action"] == "confirm_refusal"
    assert result["requires_human"] is False


def test_never_ordered_requires_human_review():
    agent = ConversationAgent("en")
    agent.start_conversation("CUSTOMER_REFUSED")

    result = agent.handle_customer_reply("I never ordered this")

    assert result["action"] == "never_ordered_review"
    assert result["requires_human"] is True
    assert result["status"] == "handoff"


def test_repeated_unclear_replies_trigger_human_handoff():
    agent = ConversationAgent("en")
    agent.start_conversation("CUSTOMER_NOT_REACHABLE")

    agent.handle_customer_reply("Maybe")
    result = agent.handle_customer_reply("I don't understand")

    assert result["action"] == "human_handoff"
    assert result["requires_human"] is True


def test_address_request_does_not_write_back_automatically():
    agent = ConversationAgent("en")
    agent.start_conversation("ADDRESS_ISSUE")

    result = agent.handle_customer_reply("My address is wrong")

    assert result["action"] == "collect_address"
    assert result["requires_writeback"] is False

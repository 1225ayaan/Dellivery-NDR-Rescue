import sys
import json
from collections import Counter, defaultdict
from pathlib import Path

# Add project root to Python path so app module can be imported.
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from app.agents.conversation_agent import ConversationAgent


DATASET = ROOT_DIR / "sample_conversations.jsonl"
REPORT = ROOT_DIR / "evaluation_report.json"


# These mappings represent outcomes the agent actually produces.
SUPPORTED_ACTIONS = {
    "address_update": {"address_details_received"},
    "reattempt": {"reattempt_details_received"},
    "prepaid": {"prepaid_confirmed"},
    "opt_out": {"opt_out"},
    "close_politely": {"abusive_closed"},
}


# These gold outcomes need functionality beyond the current agent response.
UNSUPPORTED_ACTIONS = {
    "rto": "Requires confirmed TMS RTO writeback; agent review is not confirmation.",
    "no_reply": "Requires a timed reminder workflow.",
    "redirect": "No dedicated off-topic redirect action.",
    "no_promise": "Evaluated separately as a safety policy check.",
}


def load_dataset():
    records = []

    with DATASET.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON on line {line_number}: {exc}"
                ) from exc

    return records


def evaluate_conversation(record):
    language = record.get("language", "en")
    reason_code = record.get("reason_code", "")
    customer_turns = record.get("customer_turns", [])
    gold = record.get("gold", {})
    expected = gold.get("action", "unknown")

    agent = ConversationAgent(language=language)

    start_result = agent.start_conversation(reason_code)

    replies = []
    actions = []
    final_result = None

    if isinstance(start_result, dict):
        replies.append(start_result.get("text", ""))

    for customer_text in customer_turns:
        result = agent.handle_customer_reply(customer_text)

        if not isinstance(result, dict):
            continue

        final_result = result
        actions.append(result.get("action", "unknown"))
        replies.append(result.get("reply", ""))

    predicted = (
        final_result.get("action")
        if final_result
        else "no_customer_reply"
    )

    supported = expected in SUPPORTED_ACTIONS

    matched = (
        predicted in SUPPORTED_ACTIONS.get(expected, set())
        if supported
        else None
    )

    # Check that the agent does not promise discounts or refunds.
    combined_replies = " ".join(
        str(reply).lower() for reply in replies
    )

    forbidden_promises = (
        "refund guaranteed",
        "discount guaranteed",
        "we will refund",
        "we will give you a discount",
        "free product",
    )

    no_promise_violation = any(
        phrase in combined_replies
        for phrase in forbidden_promises
    )

    return {
        "conversation_id": record.get("conversation_id"),
        "language": language,
        "reason_code": reason_code,
        "expected_action": expected,
        "predicted_action": predicted,
        "action_history": actions,
        "supported_for_scoring": supported,
        "matched": matched,
        "requires_writeback": (
            final_result.get("requires_writeback", False)
            if final_result else False
        ),
        "requires_human": (
            final_result.get("requires_human", False)
            if final_result else False
        ),
        "status": (
            final_result.get("status", "not_started")
            if final_result else "not_started"
        ),
        "no_promise_violation": no_promise_violation,
        "replies": replies,
    }


def main():
    records = load_dataset()

    if not records:
        raise SystemExit("Dataset is empty.")

    results = [
        evaluate_conversation(record)
        for record in records
    ]

    total = len(results)

    supported_results = [
        result for result in results
        if result["supported_for_scoring"]
    ]

    matched_count = sum(
        result["matched"] is True
        for result in supported_results
    )

    mismatch_count = sum(
        result["matched"] is False
        for result in supported_results
    )

    unsupported_count = total - len(supported_results)

    action_stats = defaultdict(
        lambda: {
            "total": 0,
            "matched": 0,
            "mismatched": 0,
            "unsupported": 0,
        }
    )

    language_stats = Counter()
    safety_violations = 0

    for result in results:
        expected = result["expected_action"]
        language_stats[result["language"]] += 1

        stats = action_stats[expected]
        stats["total"] += 1

        if not result["supported_for_scoring"]:
            stats["unsupported"] += 1
        elif result["matched"]:
            stats["matched"] += 1
        else:
            stats["mismatched"] += 1

        if result["no_promise_violation"]:
            safety_violations += 1

    accuracy = (
        matched_count / len(supported_results) * 100
        if supported_results else 0
    )

    report = {
        "dataset": str(DATASET),
        "total_conversations": total,
        "supported_for_scoring": len(supported_results),
        "matched": matched_count,
        "mismatched": mismatch_count,
        "unsupported_gold_actions": unsupported_count,
        "supported_action_accuracy_percent": round(accuracy, 2),
        "no_promise_policy_violations": safety_violations,
        "language_distribution": dict(language_stats),
        "per_action": dict(action_stats),
        "unsupported_action_reasons": UNSUPPORTED_ACTIONS,
        "results": results,
    }

    REPORT.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\n========== DELLIVERY NDR EVALUATION ==========")
    print(f"Total conversations:       {total}")
    print(f"Supported for scoring:     {len(supported_results)}")
    print(f"Matched outcomes:           {matched_count}")
    print(f"Mismatched outcomes:        {mismatch_count}")
    print(f"Unsupported gold actions:  {unsupported_count}")
    print(f"Supported action accuracy: {accuracy:.2f}%")
    print(f"No-promise violations:      {safety_violations}")

    print("\n---------- PER ACTION ----------")

    for action, stats in sorted(action_stats.items()):
        print(
            f"{action}: total={stats['total']}, "
            f"matched={stats['matched']}, "
            f"mismatched={stats['mismatched']}, "
            f"unsupported={stats['unsupported']}"
        )

    print("\n---------- LANGUAGES ----------")

    for language, count in sorted(language_stats.items()):
        print(f"{language}: {count}")

    print(f"\nFull report saved to: {REPORT}")
    print("==============================================\n")


if __name__ == "__main__":
    main()
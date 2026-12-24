
from flask import Blueprint, jsonify, render_template, request

from app.models import repository


ops_bp = Blueprint("ops", __name__)


@ops_bp.get("/ops")
def operations_dashboard():
    """Render the operations dashboard."""

    return render_template("ops.html")


@ops_bp.get("/ops/api/conversations")
def list_conversations():
    """List conversations with optional filters."""

    status = request.args.get("status", "").strip() or None
    search = request.args.get("search", "").strip() or None

    allowed_statuses = {"active", "closed"}

    if status and status not in allowed_statuses:
        return jsonify({
            "error": "Invalid status filter."
        }), 400

    try:
        conversations = repository.get_dashboard_conversations(
            status=status,
            search=search,
        )

        return jsonify({
            "conversations": conversations,
            "count": len(conversations),
        }), 200

    except Exception:
        return jsonify({
            "error": "Unable to load conversations."
        }), 500


@ops_bp.get("/ops/api/metrics")
def dashboard_metrics():
    """Return dashboard metrics."""

    try:
        metrics = repository.get_dashboard_metrics()

        return jsonify(metrics), 200

    except Exception:
        return jsonify({
            "error": "Unable to load dashboard metrics."
        }), 500


@ops_bp.get("/ops/api/conversations/<conversation_id>")
def conversation_details(conversation_id):
    """Return one conversation and its messages."""

    try:
        conversation = repository.get_conversation(
            conversation_id
        )

        if not conversation:
            return jsonify({
                "error": "Conversation not found."
            }), 404

        messages = repository.get_messages(
            conversation_id
        )

        return jsonify({
            "conversation": conversation,
            "messages": messages,
        }), 200

    except Exception:
        return jsonify({
            "error": "Unable to load conversation details."
        }), 500


@ops_bp.post(
    "/ops/api/conversations/<conversation_id>/takeover"
)
def human_takeover(conversation_id):
    """Transfer a conversation to a human operator."""

    try:
        conversation = repository.get_conversation(
            conversation_id
        )

        if not conversation:
            return jsonify({
                "error": "Conversation not found."
            }), 404

        if conversation["status"] == "closed":
            return jsonify({
                "error": "Closed conversations cannot be taken over."
            }), 409

        if conversation["human_takeover"]:
            return jsonify({
                "success": True,
                "message": "Conversation is already assigned to a human operator.",
                "conversation": conversation,
            }), 200

        updated_conversation = repository.update_conversation(
            conversation_id,
            human_takeover=1,
        )

        repository.save_message(
            conversation_id,
            "operator",
            "A human operator has taken over this conversation.",
        )

        return jsonify({
            "success": True,
            "message": "Conversation transferred to a human operator.",
            "conversation": updated_conversation,
        }), 200

    except Exception:
        return jsonify({
            "error": "Unable to transfer conversation."
        }), 500

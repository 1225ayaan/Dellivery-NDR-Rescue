
import json
import os
import uuid
from datetime import datetime, timezone

from cryptography.fernet import Fernet, InvalidToken

from app.models.database import get_db


def _get_credential_cipher():
    """Create an encryption helper for TMS credentials."""

    key = os.getenv("TMS_CREDENTIAL_ENCRYPTION_KEY")

    if not key:
        raise RuntimeError(
            "TMS credential encryption key is not configured."
        )

    return Fernet(key.encode("utf-8"))


def save_conversation_credential(conversation_id, api_key):
    """Encrypt and persist a conversation's TMS API key."""

    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError("A valid TMS API key is required.")

    encrypted_key = _get_credential_cipher().encrypt(
        api_key.strip().encode("utf-8")
    ).decode("utf-8")

    with get_db() as connection:
        connection.execute(
            """
            INSERT INTO conversation_credentials
                (conversation_id, encrypted_api_key)
            VALUES (?, ?)
            ON CONFLICT(conversation_id) DO UPDATE SET
                encrypted_api_key = excluded.encrypted_api_key
            """,
            (conversation_id, encrypted_key),
        )

    return True


def get_conversation_credential(conversation_id):
    """Retrieve and decrypt a conversation's TMS API key."""

    with get_db() as connection:
        row = connection.execute(
            """
            SELECT encrypted_api_key
            FROM conversation_credentials
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        ).fetchone()

    if not row:
        return None

    try:
        return _get_credential_cipher().decrypt(
            row["encrypted_api_key"].encode("utf-8")
        ).decode("utf-8")

    except (InvalidToken, ValueError):
        raise RuntimeError(
            "Unable to decrypt the stored TMS credential."
        ) from None


def save_shipment(
    awb,
    brand=None,
    reason_code=None,
    attempted_at=None,
):
    """Create or update a shipment record."""

    with get_db() as connection:
        connection.execute(
            """
            INSERT INTO shipments (
                awb,
                brand,
                reason_code,
                attempted_at
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(awb) DO UPDATE SET
                brand = COALESCE(excluded.brand, shipments.brand),
                reason_code = COALESCE(
                    excluded.reason_code,
                    shipments.reason_code
                ),
                attempted_at = COALESCE(
                    excluded.attempted_at,
                    shipments.attempted_at
                ),
                updated_at = CURRENT_TIMESTAMP
            """,
            (awb, brand, reason_code, attempted_at),
        )

    return get_shipment(awb)


def get_shipment(awb):
    """Retrieve a shipment by AWB."""

    with get_db() as connection:
        row = connection.execute(
            "SELECT * FROM shipments WHERE awb = ?",
            (awb,),
        ).fetchone()

    return dict(row) if row else None


def create_conversation(awb, language="en"):
    """Create a new customer conversation."""

    conversation_id = str(uuid.uuid4())

    with get_db() as connection:
        connection.execute(
            """
            INSERT INTO conversations (id, awb, language)
            VALUES (?, ?, ?)
            """,
            (conversation_id, awb, language),
        )

    return conversation_id


def get_conversation(conversation_id):
    """Retrieve a conversation by ID."""

    with get_db() as connection:
        row = connection.execute(
            "SELECT * FROM conversations WHERE id = ?",
            (conversation_id,),
        ).fetchone()

    return dict(row) if row else None


def get_active_conversation_by_awb(awb):
    """Retrieve the latest active conversation for an AWB."""

    with get_db() as connection:
        row = connection.execute(
            """
            SELECT * FROM conversations
            WHERE awb = ? AND status = 'active'
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (awb,),
        ).fetchone()

    return dict(row) if row else None


def save_agent_state(conversation_id, state):
    """Persist validated agent state as JSON."""

    if not isinstance(state, dict):
        raise ValueError("Agent state must be a dictionary.")

    allowed_keys = {
        "reason_code",
        "pending_action",
        "unknown_replies",
        "closed",
        "collected_data",
    }

    if not set(state).issubset(allowed_keys):
        raise ValueError("Unsupported agent state field.")

    unknown_replies = state.get("unknown_replies", 0)

    if (
        not isinstance(unknown_replies, int)
        or isinstance(unknown_replies, bool)
        or unknown_replies < 0
    ):
        raise ValueError("Invalid unknown reply count.")

    collected_data = state.get("collected_data", {})

    if not isinstance(collected_data, dict):
        raise ValueError("Collected data must be a dictionary.")

    allowed_data_fields = {
        "line1",
        "landmark",
        "city",
        "pincode",
        "date",
        "slot",
    }

    if not set(collected_data).issubset(allowed_data_fields):
        raise ValueError("Unsupported collected data field.")

    for value in collected_data.values():
        if not isinstance(value, str):
            raise ValueError("Collected data values must be strings.")

    serialized_state = json.dumps(state)

    with get_db() as connection:
        connection.execute(
            """
            UPDATE conversations
            SET agent_state = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (serialized_state, conversation_id),
        )

    return load_agent_state(conversation_id)


def load_agent_state(conversation_id):
    """Restore saved agent state."""

    conversation = get_conversation(conversation_id)

    if not conversation:
        return None

    try:
        state = json.loads(
            conversation.get("agent_state") or "{}"
        )
    except (TypeError, ValueError):
        return {}

    return state if isinstance(state, dict) else {}


def save_message(conversation_id, sender, message):
    """Save a customer or agent message."""

    if sender not in {"customer", "agent", "system", "operator"}:
        raise ValueError("Invalid message sender.")

    if not isinstance(message, str):
        raise ValueError("Message must be a string.")

    with get_db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO messages (conversation_id, sender, message)
            VALUES (?, ?, ?)
            """,
            (conversation_id, sender, message),
        )

        message_id = cursor.lastrowid

    return message_id


def get_messages(conversation_id):
    """Retrieve messages in chronological order."""

    with get_db() as connection:
        rows = connection.execute(
            """
            SELECT * FROM messages
            WHERE conversation_id = ?
            ORDER BY id ASC
            """,
            (conversation_id,),
        ).fetchall()

    return [dict(row) for row in rows]


def add_timeline_event(awb, event_type, description):
    """Record a shipment timeline event."""

    with get_db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO shipment_timeline
                (awb, event_type, description)
            VALUES (?, ?, ?)
            """,
            (awb, event_type, description),
        )

        event_id = cursor.lastrowid

    return event_id


def get_shipment_timeline(awb):
    """Retrieve shipment events in chronological order."""

    with get_db() as connection:
        rows = connection.execute(
            """
            SELECT * FROM shipment_timeline
            WHERE awb = ?
            ORDER BY id ASC
            """,
            (awb,),
        ).fetchall()

    return [dict(row) for row in rows]


def update_conversation(conversation_id, **fields):
    """Update supported conversation fields."""

    allowed_fields = {
        "language",
        "status",
        "human_takeover",
        "reminder_sent",
        "outcome",
        "resolved_at",
    }

    if not fields:
        return get_conversation(conversation_id)

    if not set(fields).issubset(allowed_fields):
        raise ValueError("Unsupported conversation field.")

    assignments = ", ".join(
        f"{field} = ?" for field in fields
    )

    values = list(fields.values())
    values.append(conversation_id)

    with get_db() as connection:
        connection.execute(
            f"""
            UPDATE conversations
            SET {assignments}, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            values,
        )

    return get_conversation(conversation_id)


def get_dashboard_conversations(status=None, search=None, limit=100):
    """Return conversations for the operations dashboard."""

    query = """
        SELECT
            c.id,
            c.awb,
            c.language,
            c.status,
            c.human_takeover,
            c.reminder_sent,
            c.outcome,
            c.created_at,
            c.updated_at,
            c.resolved_at,
            s.brand,
            s.reason_code,
            (
                SELECT m.message
                FROM messages m
                WHERE m.conversation_id = c.id
                ORDER BY m.id DESC
                LIMIT 1
            ) AS last_message
        FROM conversations c
        LEFT JOIN shipments s ON s.awb = c.awb
        WHERE 1 = 1
    """

    parameters = []

    if status:
        query += " AND c.status = ?"
        parameters.append(status)

    if search:
        query += " AND (c.awb LIKE ? OR c.id LIKE ?)"
        search_term = f"%{search}%"
        parameters.extend([search_term, search_term])

    query += " ORDER BY c.updated_at DESC LIMIT ?"
    parameters.append(max(1, min(int(limit), 500)))

    with get_db() as connection:
        rows = connection.execute(
            query,
            parameters,
        ).fetchall()

    return [dict(row) for row in rows]


def _parse_timestamp(value):
    """Parse and normalize a database timestamp to UTC."""

    if isinstance(value, datetime):
        parsed = value
    else:
        parsed = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def get_contact_sla_metrics():
    """Measure unique shipments contacted within 30 minutes of NDR."""

    with get_db() as connection:
        rows = connection.execute(
            """
            SELECT
                s.awb,
                s.attempted_at,
                MIN(c.created_at) AS contacted_at
            FROM shipments s
            JOIN conversations c ON c.awb = s.awb
            WHERE s.attempted_at IS NOT NULL
            GROUP BY s.awb, s.attempted_at
            """
        ).fetchall()

    total_attempted = 0
    contacted_within_30_minutes = 0

    for row in rows:
        total_attempted += 1

        try:
            attempted_at = _parse_timestamp(
                row["attempted_at"]
            )

            contacted_at = _parse_timestamp(
                row["contacted_at"]
            )

            elapsed_seconds = (
                contacted_at - attempted_at
            ).total_seconds()

            if 0 <= elapsed_seconds <= 1800:
                contacted_within_30_minutes += 1

        except (TypeError, ValueError):
            continue

    return {
        "total_attempted": total_attempted,
        "contacted_within_30_minutes": (
            contacted_within_30_minutes
        ),
        "contact_sla_percentage": (
            round(
                contacted_within_30_minutes
                / total_attempted * 100,
                2,
            )
            if total_attempted
            else 0
        ),
    }


def get_dashboard_metrics():
    """Return high-level operations dashboard metrics."""

    with get_db() as connection:
        row = connection.execute(
            """
            SELECT
                COUNT(*) AS total_conversations,
                SUM(
                    CASE WHEN status = 'active'
                    THEN 1 ELSE 0 END
                ) AS active_conversations,
                SUM(
                    CASE WHEN human_takeover = 1
                    THEN 1 ELSE 0 END
                ) AS human_takeovers,
                SUM(
                    CASE WHEN outcome IN (
                        'reattempt',
                        'address_update',
                        'prepaid'
                    )
                    THEN 1 ELSE 0 END
                ) AS rescued_conversations,
                SUM(
                    CASE WHEN resolved_at IS NOT NULL
                    THEN 1 ELSE 0 END
                ) AS resolved_conversations
            FROM conversations
            """
        ).fetchone()

        resolved_rows = connection.execute(
            """
            SELECT created_at, resolved_at
            FROM conversations
            WHERE resolved_at IS NOT NULL
            """
        ).fetchall()

    resolution_times = []

    for resolved_row in resolved_rows:
        try:
            created_at = datetime.fromisoformat(
                str(resolved_row["created_at"])
            )

            resolved_at = datetime.fromisoformat(
                str(resolved_row["resolved_at"])
            )

            if created_at.tzinfo is None:
                created_at = created_at.replace(
                    tzinfo=timezone.utc
                )
            else:
                created_at = created_at.astimezone(
                    timezone.utc
                )

            if resolved_at.tzinfo is None:
                resolved_at = resolved_at.replace(
                    tzinfo=timezone.utc
                )
            else:
                resolved_at = resolved_at.astimezone(
                    timezone.utc
                )

            seconds = (
                resolved_at - created_at
            ).total_seconds()

            if seconds >= 0:
                resolution_times.append(seconds)

        except (TypeError, ValueError):
            continue

    metrics = {
        key: value or 0
        for key, value in dict(row).items()
    }

    metrics["average_resolution_seconds"] = (
        round(
            sum(resolution_times) / len(resolution_times),
            2,
        )
        if resolution_times
        else 0
    )

    metrics.update(get_contact_sla_metrics())

    return metrics

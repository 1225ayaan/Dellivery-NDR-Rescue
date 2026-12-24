import os
import sqlite3

from contextlib import contextmanager


DATABASE_PATH = os.getenv(
    "DATABASE_PATH",
    "instance/dellivery.db",
)


def get_connection():
    """Create a database connection."""

    directory = os.path.dirname(os.path.abspath(DATABASE_PATH))
    os.makedirs(directory, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    return connection


@contextmanager
def get_db():
    """Provide a database connection and close it safely."""

    connection = get_connection()

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db():
    """Create tables and safely migrate existing databases."""

    with get_db() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS shipments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                awb TEXT NOT NULL UNIQUE,
                brand TEXT,
                reason_code TEXT,
                status TEXT DEFAULT 'open',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                awb TEXT NOT NULL,
                language TEXT DEFAULT 'en',
                status TEXT DEFAULT 'active',
                human_takeover INTEGER DEFAULT 0,
                reminder_sent INTEGER DEFAULT 0,
                outcome TEXT,
                agent_state TEXT DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (awb) REFERENCES shipments(awb)
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                sender TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
            );

            CREATE TABLE IF NOT EXISTS shipment_timeline (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                awb TEXT NOT NULL,
                event_type TEXT NOT NULL,
                description TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (awb) REFERENCES shipments(awb)
            );

            CREATE INDEX IF NOT EXISTS idx_conversations_awb
            ON conversations(awb);

            CREATE INDEX IF NOT EXISTS idx_messages_conversation
            ON messages(conversation_id);

            CREATE INDEX IF NOT EXISTS idx_timeline_awb
            ON shipment_timeline(awb);
        """)

        # Migration for databases created before agent_state existed.
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(conversations)"
            ).fetchall()
        }

        if "agent_state" not in columns:
            connection.execute(
                """
                ALTER TABLE conversations
                ADD COLUMN agent_state TEXT DEFAULT '{}'
                """
            )
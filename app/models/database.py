import os
import sqlite3

from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row


DATABASE_PATH = os.getenv(
    "DATABASE_PATH",
    "instance/dellivery.db",
)

_DEFAULT_DATABASE_PATH = DATABASE_PATH


def use_postgres():
    """Use PostgreSQL when DATABASE_URL is configured for production."""

    return bool(
        os.getenv("DATABASE_URL")
        and DATABASE_PATH == _DEFAULT_DATABASE_PATH
    )


class PostgresCursor:
    """Provide the cursor interface used by the repository."""

    def __init__(self, cursor, lastrowid=None):
        self.cursor = cursor
        self.lastrowid = lastrowid

    def fetchone(self):
        return self.cursor.fetchone()

    def fetchall(self):
        return self.cursor.fetchall()


class PostgresConnection:
    """Provide SQLite-compatible query execution for PostgreSQL."""

    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, parameters=()):
        sql = query.replace("?", "%s")

        normalized = sql.strip().upper()

        needs_id = normalized.startswith(
            (
                "INSERT INTO MESSAGES",
                "INSERT INTO SHIPMENT_TIMELINE",
            )
        )

        if needs_id and "RETURNING" not in normalized:
            sql += " RETURNING id"

        cursor = self.connection.execute(
            sql,
            parameters or (),
        )

        lastrowid = None

        if needs_id:
            row = cursor.fetchone()
            lastrowid = row["id"] if row else None

        return PostgresCursor(cursor, lastrowid)

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        self.connection.close()


def get_connection():
    """Create a database connection."""

    if use_postgres():
        connection = psycopg.connect(
            os.environ["DATABASE_URL"],
            connect_timeout=15,
            row_factory=dict_row,
        )

        return PostgresConnection(connection)

    directory = os.path.dirname(
        os.path.abspath(DATABASE_PATH)
    )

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

    if use_postgres():
        statements = [
            """
            CREATE TABLE IF NOT EXISTS shipments (
                id BIGSERIAL PRIMARY KEY,
                awb TEXT NOT NULL UNIQUE,
                brand TEXT,
                reason_code TEXT,
                status TEXT DEFAULT 'open',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                attempted_at TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                awb TEXT NOT NULL,
                language TEXT DEFAULT 'en',
                status TEXT DEFAULT 'active',
                human_takeover SMALLINT DEFAULT 0,
                reminder_sent SMALLINT DEFAULT 0,
                outcome TEXT,
                agent_state TEXT DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                resolved_at TIMESTAMP,
                FOREIGN KEY (awb) REFERENCES shipments(awb)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS messages (
                id BIGSERIAL PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                sender TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS shipment_timeline (
                id BIGSERIAL PRIMARY KEY,
                awb TEXT NOT NULL,
                event_type TEXT NOT NULL,
                description TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (awb) REFERENCES shipments(awb)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS conversation_credentials (
                conversation_id TEXT PRIMARY KEY,
                encrypted_api_key TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_conversations_awb
            ON conversations(awb)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_messages_conversation
            ON messages(conversation_id)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_timeline_awb
            ON shipment_timeline(awb)
            """,
        ]

        with get_db() as connection:

            # Prevent concurrent Vercel instances from
            # running PostgreSQL migrations simultaneously.
            # This transaction-level lock is released on commit.
            connection.execute(
                "SELECT pg_advisory_xact_lock(1225122512)"
            )

            for statement in statements:
                connection.execute(statement)

            connection.execute(
                """
                ALTER TABLE shipments
                ADD COLUMN IF NOT EXISTS attempted_at TIMESTAMP
                """
            )

            connection.execute(
                """
                ALTER TABLE conversations
                ADD COLUMN IF NOT EXISTS agent_state TEXT DEFAULT '{}'
                """
            )

            connection.execute(
                """
                ALTER TABLE conversations
                ADD COLUMN IF NOT EXISTS resolved_at TIMESTAMP
                """
            )

        return

    with get_db() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS shipments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                awb TEXT NOT NULL UNIQUE,
                brand TEXT,
                reason_code TEXT,
                status TEXT DEFAULT 'open',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                attempted_at TIMESTAMP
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
                resolved_at TIMESTAMP,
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

            CREATE TABLE IF NOT EXISTS conversation_credentials (
                conversation_id TEXT PRIMARY KEY,
                encrypted_api_key TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
            );

            CREATE INDEX IF NOT EXISTS idx_conversations_awb
            ON conversations(awb);

            CREATE INDEX IF NOT EXISTS idx_messages_conversation
            ON messages(conversation_id);

            CREATE INDEX IF NOT EXISTS idx_timeline_awb
            ON shipment_timeline(awb);
        """)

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

        if "resolved_at" not in columns:
            connection.execute(
                """
                ALTER TABLE conversations
                ADD COLUMN resolved_at TIMESTAMP
                """
            )

        shipment_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(shipments)"
            ).fetchall()
        }

        if "attempted_at" not in shipment_columns:
            connection.execute(
                """
                ALTER TABLE shipments
                ADD COLUMN attempted_at TIMESTAMP
                """
            )
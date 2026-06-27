"""
Database helpers.

Provides a thin connection-pool wrapper around psycopg2 so the rest
of the app never touches raw connection strings.
"""

import psycopg2
from psycopg2.extras import RealDictCursor


def get_connection(database_url: str):
    """Return a new psycopg2 connection."""
    return psycopg2.connect(database_url, cursor_factory=RealDictCursor)


def init_db(database_url: str) -> None:
    """Create the tasks table if it doesn't exist."""
    conn = get_connection(database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id          SERIAL PRIMARY KEY,
                    title       VARCHAR(200)  NOT NULL,
                    description TEXT          DEFAULT '',
                    completed   BOOLEAN       DEFAULT FALSE,
                    created_at  TIMESTAMP     DEFAULT NOW()
                );
                """
            )
        conn.commit()
    finally:
        conn.close()

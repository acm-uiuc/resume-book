import psycopg
import pytest


@pytest.fixture
def db_connection():
    conn = psycopg.connect(
        host="127.0.0.1",
        port=5433,
        dbname="resume_book_test",
        user="resume_test",
        password="local_test_only",
    )
    try:
        conn.execute("""
            CREATE TEMP TABLE resume_embeddings (
                username text NOT NULL,
                index integer NOT NULL DEFAULT 0,
                text text NOT NULL,
                hash text NOT NULL,
                model text,
                embedding vector(1024),
                updated_at timestamp with time zone NOT NULL DEFAULT now(),
                PRIMARY KEY (username, index)
            )
        """)
        yield conn
    finally:
        try:
            conn.rollback()
        finally:
            conn.close()

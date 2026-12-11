import json
from pathlib import Path
from unittest.mock import Mock

import pytest


QUERY_VECTOR = [1.0, 0.0] + [0.0] * 1022


@pytest.fixture
def server(monkeypatch):
    # Lambda packages util as a top-level module and initializes clients on import.
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "api"))
    monkeypatch.setattr("boto3.Session", Mock())
    monkeypatch.setattr(
        "util.secretsmanager.get_parameter_from_sm",
        Mock(return_value={"openrouter_key": "test"}),
    )
    from api.util import server

    monkeypatch.setattr(server, "get_lambda_client", Mock())
    monkeypatch.setattr(server, "embed_texts", Mock(return_value=[QUERY_VECTOR]))
    return server


@pytest.fixture
def profiles(db_connection, server, monkeypatch):
    db_connection.execute("""
        CREATE TEMP TABLE student_profile_details (
            username text PRIMARY KEY, name text, email text, resumepdfurl text
        )
    """)
    db_connection.execute("""
        CREATE TEMP TABLE degree_listings (
            username text, yearEnded integer, level text, major text[], gpa real
        )
    """)
    with db_connection.cursor() as cur:
        for username, gpa in [("z-close", 3.8), ("b-far", 3.7), ("a-missing", 3.5), ("excluded", 2.0)]:
            cur.execute(
                "INSERT INTO student_profile_details (username, name) VALUES (%s, %s)",
                (username, username),
            )
            cur.execute(
                "INSERT INTO degree_listings (username, gpa) VALUES (%s, %s)",
                (username, gpa),
            )
        for username, vector in [
            ("z-close", QUERY_VECTOR),
            ("b-far", [0.0, 1.0] + [0.0] * 1022),
            ("excluded", QUERY_VECTOR),
        ]:
            cur.execute(
                """INSERT INTO resume_embeddings (username, text, hash, model, embedding)
                   VALUES (%s, 'resume', 'test', %s, %s::vector)""",
                (username, server.EMBEDDING_MODEL, vector),
            )
    monkeypatch.setattr(server, "get_db_connection", Mock(return_value=db_connection))
    return db_connection


def post_search(server, payload):
    response = server.app.resolve(
        {
            "httpMethod": "POST",
            "path": "/api/v1/recruiter/search",
            "requestContext": {"stage": "test"},
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(payload),
        },
        None,
    )
    return response["statusCode"], json.loads(response["body"])


@pytest.mark.parametrize("payload", [{}, {"semantic_query": "  "}], ids=["omitted", "whitespace"])
def test_filter_only_search(server, profiles, payload):
    status, rows = post_search(server, payload)

    assert status == 200
    assert sorted(row["username"] for row in rows) == ["a-missing", "b-far", "z-close"]
    assert all("cosineDistance" not in row for row in rows)
    server.embed_texts.assert_not_called()
    server.get_lambda_client.assert_not_called()


def test_semantic_search_orders_eligible_profiles(server, profiles):
    status, rows = post_search(server, {"semantic_query": "data pipelines"})

    assert status == 200
    assert [row["username"] for row in rows] == ["z-close", "b-far", "a-missing"]
    assert [row["cosineDistance"] for row in rows] == [0.0, 1.0, None]
    server.embed_texts.assert_called_once_with(["data pipelines"], server.get_lambda_client.return_value)


def test_all_eligible_profiles_unranked(server, profiles):
    profiles.execute("UPDATE pg_temp.resume_embeddings SET embedding = NULL")

    status, rows = post_search(server, {"semantic_query": "data pipelines"})

    assert status == 200
    assert [row["username"] for row in rows] == ["a-missing", "b-far", "z-close"]
    assert all(row["cosineDistance"] is None for row in rows)


def test_stale_model_embeddings_unranked(server, profiles):
    profiles.execute(
        "UPDATE pg_temp.resume_embeddings SET model = 'old-model' WHERE username = 'z-close'"
    )

    status, rows = post_search(server, {"semantic_query": "data pipelines"})

    assert status == 200
    assert [row["username"] for row in rows] == ["b-far", "a-missing", "z-close"]
    assert [row["cosineDistance"] for row in rows] == [1.0, None, None]


def test_search_error_hides_details(server, profiles):
    server.embed_texts.side_effect = RuntimeError("arn:aws:lambda:secret")

    status, body = post_search(server, {"semantic_query": "data pipelines"})

    assert status == 500
    assert body == {"message": "Error performing profile search"}


def test_no_profiles_pass_filters(server, profiles):
    assert post_search(server, {"semantic_query": "data pipelines", "gpa": 4.0}) == (200, [])


def test_embedding_failure_returns_server_error(server, monkeypatch):
    server.embed_texts.side_effect = RuntimeError("embedding service unavailable")
    database = Mock()
    monkeypatch.setattr(server, "get_db_connection", database)

    status, body = post_search(server, {"semantic_query": "data pipelines"})

    assert status == 500
    assert body["message"] == "Error performing profile search"
    database.assert_not_called()

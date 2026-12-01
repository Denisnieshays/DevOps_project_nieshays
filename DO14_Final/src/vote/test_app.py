import json
from unittest.mock import MagicMock

import pytest

import app as vote_app


@pytest.fixture
def client(monkeypatch):
    fake_redis = MagicMock()
    monkeypatch.setattr(vote_app, "get_redis", lambda: fake_redis)
    vote_app.app.config["TESTING"] = True
    with vote_app.app.test_client() as test_client:
        yield test_client, fake_redis


def test_get_renders_the_voting_page(client):
    test_client, _ = client
    response = test_client.get("/")
    assert response.status_code == 200
    assert vote_app.option_a.encode() in response.data
    assert vote_app.option_b.encode() in response.data


def test_get_sets_a_voter_id_cookie(client):
    test_client, _ = client
    response = test_client.get("/")
    assert "voter_id" in response.headers.get("Set-Cookie", "")


def test_post_pushes_the_vote_to_redis(client):
    test_client, fake_redis = client
    response = test_client.post("/", data={"vote": "a"})
    assert response.status_code == 200
    fake_redis.rpush.assert_called_once()
    queue_name, payload = fake_redis.rpush.call_args[0]
    assert queue_name == "votes"
    data = json.loads(payload)
    assert data["vote"] == "a"
    assert "voter_id" in data


def test_post_reuses_the_existing_voter_id_cookie(client):
    test_client, fake_redis = client
    test_client.set_cookie("voter_id", "existing-voter")
    test_client.post("/", data={"vote": "b"})
    data = json.loads(fake_redis.rpush.call_args[0][1])
    assert data["voter_id"] == "existing-voter"


def test_post_generates_a_new_voter_id_when_none_is_set(client):
    test_client, fake_redis = client
    test_client.post("/", data={"vote": "a"})
    data = json.loads(fake_redis.rpush.call_args[0][1])
    assert data["voter_id"]


def test_two_anonymous_voters_get_different_voter_ids(client):
    test_client_a, fake_redis = client
    test_client_a.post("/", data={"vote": "a"})
    first_voter_id = json.loads(fake_redis.rpush.call_args[0][1])["voter_id"]

    with vote_app.app.test_client() as test_client_b:
        test_client_b.post("/", data={"vote": "b"})
        second_voter_id = json.loads(fake_redis.rpush.call_args[0][1])["voter_id"]

    assert first_voter_id != second_voter_id

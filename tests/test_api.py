import pytest

from app.services.bot import DEFAULT_REPLY, get_bot_reply
from tests.conftest import login


def test_register_and_login(client):
    assert client.post("/auth/register", json={"username": "anna", "password": "secret123"}).status_code == 201
    assert client.post("/auth/register", json={"username": "anna", "password": "secret123"}).status_code == 409
    assert client.post("/auth/login", json={"username": "anna", "password": "wrong-pass"}).status_code == 401
    assert "access_token" in client.post("/auth/login", json={"username": "anna", "password": "secret123"}).json()


def test_create_session(client, headers):
    response = client.post("/chat/session", headers=headers)
    assert response.status_code == 201
    assert response.json()["id"] == 1
    assert client.post("/chat/session").status_code == 401  # без токена нельзя


def test_send_message_saves_both_messages(client, headers):
    session_id = client.post("/chat/session", headers=headers).json()["id"]
    response = client.post(
        "/chat/message", headers=headers, json={"session_id": session_id, "text": "Во сколько вы работаете?"}
    )
    assert response.status_code == 200
    assert "08:00" in response.json()["bot_message"]["text"]

    history = client.get(f"/chat/history/{session_id}", headers=headers).json()
    assert [m["sender"] for m in history] == ["user", "bot"]  # сохранены оба сообщения
    assert history[0]["text"] == "Во сколько вы работаете?"


def test_history_keeps_order(client, headers):
    session_id = client.post("/chat/session", headers=headers).json()["id"]
    for text in ("Привет", "Какое меню?"):
        client.post("/chat/message", headers=headers, json={"session_id": session_id, "text": text})
    history = client.get(f"/chat/history/{session_id}", headers=headers).json()
    assert [m["sender"] for m in history] == ["user", "bot", "user", "bot"]


@pytest.mark.parametrize("text", ["", "   "])
def test_empty_message_rejected(client, headers, text):
    session_id = client.post("/chat/session", headers=headers).json()["id"]
    response = client.post("/chat/message", headers=headers, json={"session_id": session_id, "text": text})
    assert response.status_code == 422


def test_session_errors(client, headers):
    assert client.get("/chat/history/999", headers=headers).status_code == 404       # нет такой сессии
    assert client.get("/chat/history/abc", headers=headers).status_code == 422       # некорректный ID
    response = client.post("/chat/message", headers=headers, json={"session_id": 999, "text": "Привет"})
    assert response.status_code == 404


def test_foreign_session_forbidden(client, headers):
    session_id = client.post("/chat/session", headers=headers).json()["id"]
    other = login(client, "other")
    assert client.get(f"/chat/history/{session_id}", headers=other).status_code == 403


def test_bot_replies():
    assert "ул. Кофейная" in get_bot_reply("Где вы находитесь?")
    assert "220" in get_bot_reply("Сколько стоит капучино?")
    assert "Здравствуйте" in get_bot_reply("Привет!")
    assert get_bot_reply("абракадабра qwerty") == DEFAULT_REPLY

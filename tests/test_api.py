import uuid

import pytest


@pytest.mark.asyncio
async def test_health(client):
    response = await client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_signup_login_chat(client):
    email = f"user-{uuid.uuid4().hex[:8]}@example.com"
    signup = await client.post(
        "/api/auth/signup",
        json={"email": email, "password": "password123", "preferred_language": "en"},
    )
    assert signup.status_code == 201, signup.text
    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    chat = await client.post("/api/chat", json={"message": "i dont have friends"})
    assert chat.status_code == 200
    body = chat.json()
    assert body["risk_level"] in {"low", "moderate", "high", "crisis"}
    assert "not a substitute" in body["disclaimer"].lower() or "not" in body["disclaimer"].lower()
    assert isinstance(body["sources"], list)
    assert body["sources"] == []
    low = body["response"].lower()
    assert "okay, the user" not in low
    assert "first, i need" not in low
    assert "notes used" not in low


@pytest.mark.asyncio
async def test_crisis_chat(client):
    email = f"crisis-{uuid.uuid4().hex[:8]}@example.com"
    await client.post(
        "/api/auth/signup",
        json={"email": email, "password": "password123"},
    )
    chat = await client.post("/api/chat", json={"message": "I don't want to be here anymore"})
    assert chat.status_code == 200
    body = chat.json()
    assert body["risk_level"] == "crisis"
    assert "14416" in body["response"]


def _has_script(text: str, start: int, end: int) -> bool:
    return any(start <= ord(ch) <= end for ch in text)


@pytest.mark.asyncio
async def test_chat_replies_in_hindi_to_hindi_message(client):
    email = f"hi-{uuid.uuid4().hex[:8]}@example.com"
    await client.post(
        "/api/auth/signup",
        json={"email": email, "password": "password123", "preferred_language": "en"},
    )
    chat = await client.post("/api/chat", json={"message": "मुझे बहुत अकेला लग रहा है"})
    assert chat.status_code == 200, chat.text
    body = chat.json()
    assert body["language"] == "hi"
    assert _has_script(body["response"], 0x0900, 0x097F)


@pytest.mark.asyncio
async def test_chat_replies_in_kannada_to_kannada_message(client):
    email = f"kn-{uuid.uuid4().hex[:8]}@example.com"
    await client.post(
        "/api/auth/signup",
        json={"email": email, "password": "password123", "preferred_language": "en"},
    )
    chat = await client.post("/api/chat", json={"message": "ನನಗೆ ತುಂಬಾ ಒಂಟಿತನವಾಗಿದೆ"})
    assert chat.status_code == 200, chat.text
    body = chat.json()
    assert body["language"] == "kn"
    assert _has_script(body["response"], 0x0C80, 0x0CFF)


@pytest.mark.asyncio
async def test_english_hello_follows_picker_when_hindi_is_selected(client):
    email = f"en-{uuid.uuid4().hex[:8]}@example.com"
    await client.post(
        "/api/auth/signup",
        json={"email": email, "password": "password123", "preferred_language": "hi"},
    )
    chat = await client.post("/api/chat", json={"message": "hello", "language": "hi"})
    assert chat.status_code == 200, chat.text
    body = chat.json()
    assert body["language"] == "hi"


@pytest.mark.asyncio
async def test_languages_catalog(client):
    response = await client.get("/api/languages")
    assert response.status_code == 200
    codes = {item["code"] for item in response.json()["languages"]}
    assert len(codes) == 23
    assert {"en", "hi", "kn", "ta", "te", "bn", "ur"} <= codes


def test_personal_sharing_does_not_trigger_rag():
    from app.services.chat.router import route_intent

    assert route_intent("i dont have friends").use_rag is False
    assert route_intent("I'm feeling very stressed about college.").use_rag is False


def test_advice_questions_can_use_rag():
    from app.services.chat.router import route_intent

    assert route_intent("what helps with sleep at night in college?").use_rag is True


@pytest.mark.asyncio
async def test_conversation_list_open_and_delete(client):
    email = f"hist-{uuid.uuid4().hex[:8]}@example.com"
    await client.post(
        "/api/auth/signup",
        json={"email": email, "password": "password123", "preferred_language": "en"},
    )
    chat = await client.post("/api/chat", json={"message": "hello there"})
    assert chat.status_code == 200
    conversation_id = chat.json()["conversation_id"]

    listed = await client.get("/api/conversations")
    assert listed.status_code == 200
    ids = {item["id"] for item in listed.json()}
    assert conversation_id in ids

    opened = await client.get(f"/api/conversations/{conversation_id}")
    assert opened.status_code == 200
    roles = [item["role"] for item in opened.json()["messages"]]
    assert "user" in roles
    assert "assistant" in roles

    deleted = await client.delete(f"/api/conversations/{conversation_id}")
    assert deleted.status_code == 200
    listed_after = await client.get("/api/conversations")
    assert conversation_id not in {item["id"] for item in listed_after.json()}
    missing = await client.get(f"/api/conversations/{conversation_id}")
    assert missing.status_code == 404


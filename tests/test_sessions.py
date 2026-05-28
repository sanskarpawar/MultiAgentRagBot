import pytest

from app.agents.intent import Intent


def test_create_and_list_sessions(client, auth_headers):
    create = client.post("/sessions", headers=auth_headers, json={})
    assert create.status_code == 201
    session = create.json()
    assert session["session_id"]
    assert session["title"] == "New chat"
    assert session["messages"] == []

    listing = client.get("/sessions", headers=auth_headers)
    assert listing.status_code == 200
    assert any(s["session_id"] == session["session_id"] for s in listing.json())


@pytest.mark.asyncio
async def test_chat_persists_history_in_session(client, auth_headers, monkeypatch):
    create = client.post("/sessions", headers=auth_headers, json={"title": "Test chat"})
    session_id = create.json()["session_id"]

    async def fake_rephrase(self, query, history):
        return query

    async def fake_classify(self, rephrased_query, history=None):
        return Intent.GENERAL

    async def fake_general(self, rephrased_query, history):
        return "Hi there!"

    monkeypatch.setattr("app.agents.rephraser.QueryRephraser.rephrase", fake_rephrase)
    monkeypatch.setattr("app.agents.intent.IntentClassifier.classify", fake_classify)
    monkeypatch.setattr("app.agents.general_agent.GeneralAgent.answer", fake_general)

    chat = client.post(
        "/chat",
        headers=auth_headers,
        json={"query": "Hello", "session_id": session_id},
    )
    assert chat.status_code == 200
    assert chat.json()["session_id"] == session_id

    detail = client.get(f"/sessions/{session_id}", headers=auth_headers)
    messages = detail.json()["messages"]
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Hello"
    assert messages[1]["role"] == "assistant"


@pytest.mark.asyncio
async def test_chat_uses_session_history_for_rephrase(client, auth_headers, monkeypatch):
    create = client.post("/sessions", headers=auth_headers, json={})
    session_id = create.json()["session_id"]
    store = __import__(
        "app.services.chat_session_store", fromlist=["get_chat_session_store"]
    ).get_chat_session_store()
    store.append_exchange(
        session_id,
        user_content="What is your refund policy?",
        assistant_content="Refunds are processed within 7 days.",
        title_from_first_message=True,
    )

    rephrase_inputs: list[tuple[str, int]] = []

    async def track_rephrase(self, query, history):
        rephrase_inputs.append((query, len(history)))
        return "What is the cancellation policy?"

    async def fake_classify(self, rephrased_query, history=None):
        return Intent.FAQ

    async def fake_faq(self, rephrased_query):
        return "Cancellations within 24 hours."

    monkeypatch.setattr("app.agents.rephraser.QueryRephraser.rephrase", track_rephrase)
    monkeypatch.setattr("app.agents.intent.IntentClassifier.classify", fake_classify)
    monkeypatch.setattr("app.orchestrator.parent.ParentOrchestrator._handle_faq", fake_faq)

    client.post(
        "/chat",
        headers=auth_headers,
        json={"query": "What about cancellation?", "session_id": session_id},
    )

    assert rephrase_inputs
    assert rephrase_inputs[0][1] == 2

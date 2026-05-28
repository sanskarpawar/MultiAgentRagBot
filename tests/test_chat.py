import pytest

from app.agents.intent import Intent


@pytest.mark.asyncio
async def test_chat_faq_flow(client, auth_headers, sample_faq_xlsx, monkeypatch):
    def fake_embed_documents(texts):
        return [[0.1, 0.2, 0.3] for _ in texts]

    def fake_embed_query(text):
        return [0.1, 0.2, 0.3]

    monkeypatch.setattr(
        "app.services.embedding_service.EmbeddingService.embed_documents",
        lambda self, texts: fake_embed_documents(texts),
    )
    monkeypatch.setattr(
        "app.services.embedding_service.EmbeddingService.embed_query",
        lambda self, text: fake_embed_query(text),
    )

    async def fake_rephrase(self, query, history):
        return "What is your refund policy?"

    async def fake_classify(self, rephrased_query):
        return Intent.FAQ

    async def fake_rag_answer(self, rephrased_query):
        return "Refunds are processed within 7 days."

    monkeypatch.setattr("app.agents.rephraser.QueryRephraser.rephrase", fake_rephrase)
    monkeypatch.setattr("app.agents.intent.IntentClassifier.classify", fake_classify)
    monkeypatch.setattr("app.agents.rag_agent.RAGAgent.answer", fake_rag_answer)

    upload = client.post(
        "/upload-faq",
        headers=auth_headers,
        files={
            "file": (
                "faq.xlsx",
                sample_faq_xlsx,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload.status_code == 200

    response = client.post(
        "/chat",
        headers=auth_headers,
        json={
            "query": "What about refunds?",
            "history": [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi, how can I help?"},
            ],
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "FAQ"
    assert "7 days" in data["answer"]
    assert data["rephrased_query"]


@pytest.mark.asyncio
async def test_chat_weather_intent(client, auth_headers, monkeypatch):
    async def fake_rephrase(self, query, history):
        return query

    async def fake_classify(self, rephrased_query):
        return Intent.WEATHER

    async def fake_handle_weather(self, rephrased_query):
        return "It is 20°C and clear in London."

    monkeypatch.setattr("app.agents.rephraser.QueryRephraser.rephrase", fake_rephrase)
    monkeypatch.setattr("app.agents.intent.IntentClassifier.classify", fake_classify)
    monkeypatch.setattr("app.agents.tool_agent.ToolAgent.handle_weather", fake_handle_weather)

    response = client.post(
        "/chat",
        headers=auth_headers,
        json={"query": "What's the weather?", "history": []},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "WEATHER"
    assert "20" in data["answer"]


@pytest.mark.asyncio
async def test_chat_todo_intent(client, auth_headers, monkeypatch):
    async def fake_rephrase(self, query, history):
        return "List all my tasks"

    async def fake_classify(self, rephrased_query):
        return Intent.TODO

    async def fake_handle_todo(self, rephrased_query):
        return "You have no tasks yet."

    monkeypatch.setattr("app.agents.rephraser.QueryRephraser.rephrase", fake_rephrase)
    monkeypatch.setattr("app.agents.intent.IntentClassifier.classify", fake_classify)
    monkeypatch.setattr("app.agents.tool_agent.ToolAgent.handle_todo", fake_handle_todo)

    response = client.post(
        "/chat",
        headers=auth_headers,
        json={"query": "show tasks", "history": []},
    )
    assert response.status_code == 200
    assert response.json()["intent"] == "TODO"

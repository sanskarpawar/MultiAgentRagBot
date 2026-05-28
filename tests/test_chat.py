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

    async def fake_classify(self, rephrased_query, history=None):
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

    async def fake_classify(self, rephrased_query, history=None):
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
async def test_chat_todo_intent_routes_to_mcp(client, auth_headers, monkeypatch):
    async def fake_rephrase(self, query, history):
        return "List all my tasks"

    async def fake_classify(self, rephrased_query, history=None):
        return Intent.TODO

    mcp_calls: list[tuple[str, dict]] = []

    async def fake_call_tool(self, tool_name, arguments=None):
        mcp_calls.append((tool_name, arguments or {}))
        return {"tasks": [{"id": 1, "title": "Buy milk", "description": "", "completed": False}]}

    async def fake_complete(settings, *, system_prompt, user_prompt, temperature=0.2):
        return "You have 1 task: Buy milk (id 1)."

    monkeypatch.setattr("app.agents.rephraser.QueryRephraser.rephrase", fake_rephrase)
    monkeypatch.setattr("app.agents.intent.IntentClassifier.classify", fake_classify)
    monkeypatch.setattr("app.services.mcp_todo_client.MCPTodoClient.call_tool", fake_call_tool)
    monkeypatch.setattr("app.agents.sk_factory.complete_chat", fake_complete)

    response = client.post(
        "/chat",
        headers=auth_headers,
        json={"query": "show tasks", "history": []},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "TODO"
    assert mcp_calls
    assert mcp_calls[0][0] == "list_tasks"


@pytest.mark.asyncio
async def test_chat_skips_rephrase_without_history(client, auth_headers, monkeypatch):
    async def fake_classify(self, rephrased_query, history=None):
        assert rephrased_query == "Hello"
        return Intent.GENERAL

    async def fake_general_answer(self, rephrased_query, history):
        assert rephrased_query == "Hello"
        return "Hello! How can I help?"

    monkeypatch.setattr("app.agents.intent.IntentClassifier.classify", fake_classify)
    monkeypatch.setattr("app.agents.general_agent.GeneralAgent.answer", fake_general_answer)

    response = client.post(
        "/chat",
        headers=auth_headers,
        json={"query": "Hello", "history": []},
    )
    assert response.status_code == 200
    assert response.json()["rephrased_query"] == "Hello"


@pytest.mark.asyncio
async def test_chat_general_intent_greeting(client, auth_headers, monkeypatch):
    async def fake_rephrase(self, query, history):
        return query

    async def fake_classify(self, rephrased_query, history=None):
        return Intent.GENERAL

    async def fake_general_answer(self, rephrased_query, history):
        return "Hello! I can help with FAQ questions, weather, and todos."

    monkeypatch.setattr("app.agents.rephraser.QueryRephraser.rephrase", fake_rephrase)
    monkeypatch.setattr("app.agents.intent.IntentClassifier.classify", fake_classify)
    monkeypatch.setattr("app.agents.general_agent.GeneralAgent.answer", fake_general_answer)

    response = client.post(
        "/chat",
        headers=auth_headers,
        json={"query": "Hi there!", "history": []},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "GENERAL"
    assert "Hello" in data["answer"]


@pytest.mark.asyncio
async def test_chat_faq_not_found_uses_llm(client, auth_headers, sample_faq_xlsx, monkeypatch):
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
        return "What is your pet policy?"

    async def fake_classify(self, rephrased_query, history=None):
        return Intent.FAQ

    async def fake_not_found(self, rephrased_query, retrieved_snippets=""):
        return (
            "I searched the uploaded FAQ but could not find anything about pet policy. "
            "Try asking about refunds or cancellations."
        )

    monkeypatch.setattr("app.agents.rephraser.QueryRephraser.rephrase", fake_rephrase)
    monkeypatch.setattr("app.agents.intent.IntentClassifier.classify", fake_classify)
    monkeypatch.setattr("app.agents.rag_agent.RAGAgent.answer", fake_not_found)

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
        json={"query": "What is your pet policy?", "history": []},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "FAQ"
    assert "could not find" in data["answer"].lower() or "searched" in data["answer"].lower()

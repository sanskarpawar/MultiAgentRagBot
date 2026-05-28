import pytest

from app.agents.intent import _looks_like_faq_domain, _looks_like_implicit_todo


def test_implicit_todo_detects_interview_statement():
    assert _looks_like_implicit_todo("I have an interview today at 5")
    assert _looks_like_implicit_todo("I have an interview todat ay 5")


def test_implicit_todo_detects_meeting_and_reminders():
    assert _looks_like_implicit_todo("Meeting with John at 3pm tomorrow")
    assert _looks_like_implicit_todo("Don't forget to call mom")


def test_faq_domain_detects_hosting_dns_networking():
    assert _looks_like_faq_domain("How do I add a CNAME record?")
    assert _looks_like_faq_domain("What is DNS propagation?")
    assert _looks_like_faq_domain("SSL certificate not working on my website")
    assert _looks_like_faq_domain("Shared hosting vs VPS")


def test_faq_domain_not_triggered_for_pure_weather_or_greeting():
    assert not _looks_like_faq_domain("Hi")
    assert not _looks_like_faq_domain("What's the weather today?")


def test_implicit_todo_rejects_greetings_and_faq_weather():
    assert not _looks_like_implicit_todo("Hi")
    assert not _looks_like_implicit_todo("Hello, how are you?")
    assert not _looks_like_implicit_todo("What's the weather in London?")
    assert not _looks_like_implicit_todo("What is your refund policy?")


@pytest.mark.asyncio
async def test_chat_interview_statement_routes_to_todo_mcp(client, auth_headers, monkeypatch):
    create = client.post("/sessions", headers=auth_headers, json={})
    session_id = create.json()["session_id"]

    mcp_calls: list[tuple[str, dict]] = []

    async def fake_rephrase(self, query, history):
        return query

    async def fake_call_tool(self, tool_name, arguments=None):
        mcp_calls.append((tool_name, arguments or {}))
        return {
            "id": 1,
            "title": arguments.get("title", ""),
            "description": "",
            "completed": False,
        }

    async def fake_complete(settings, *, system_prompt, user_prompt, temperature=0.2):
        return "Done."

    monkeypatch.setattr("app.agents.rephraser.QueryRephraser.rephrase", fake_rephrase)
    monkeypatch.setattr("app.services.mcp_todo_client.MCPTodoClient.call_tool", fake_call_tool)
    monkeypatch.setattr("app.agents.sk_factory.complete_chat", fake_complete)

    response = client.post(
        "/chat",
        headers=auth_headers,
        json={"query": "I have interview today at 5", "session_id": session_id},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"] == "TODO"
    assert mcp_calls
    assert mcp_calls[0][0] == "create_task"
    assert "interview" in mcp_calls[0][1]["title"].lower()

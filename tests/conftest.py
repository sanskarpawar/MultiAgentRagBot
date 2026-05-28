import os
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

# Set test env before app imports
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("AUTH_USERNAME", "demo")
os.environ.setdefault("AUTH_PASSWORD", "demo")
os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("OPENWEATHER_API_KEY", "")

from app.agents.sk_factory import reset_kernel_for_tests
from app.config import get_settings
from app.main import app
from app.services.chat_session_store import ChatSessionStore
from app.services.todo_repository import get_todo_repository


@pytest.fixture(autouse=True)
def reset_singletons(tmp_path, monkeypatch):
    chroma_dir = tmp_path / "chroma"
    monkeypatch.setenv("CHROMA_PERSIST_DIR", str(chroma_dir))
    monkeypatch.setenv("CHAT_SESSIONS_PATH", str(tmp_path / "chat_sessions.json"))
    get_settings.cache_clear()
    ChatSessionStore.reset_singleton()
    reset_kernel_for_tests()
    get_todo_repository().reset_for_tests()
    yield
    get_settings.cache_clear()
    reset_kernel_for_tests()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def auth_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/auth/login",
        json={"username": "demo", "password": "demo"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sample_faq_xlsx() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Question", "Answer"])
    sheet.append(["What is your refund policy?", "Refunds are processed within 7 days."])
    sheet.append(
        ["What is your cancellation policy?", "Cancellations are allowed within 24 hours."],
    )
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()

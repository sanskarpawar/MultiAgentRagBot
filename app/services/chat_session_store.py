import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

from app.config.settings import get_settings
from app.schemas.chat import ChatHistoryMessage


@dataclass
class ChatSession:
    session_id: str
    title: str
    created_at: str
    updated_at: str
    messages: list[ChatHistoryMessage] = field(default_factory=list)


class ChatSessionStore:
    """In-memory session store with optional JSON persistence."""

    _instance: "ChatSessionStore | None" = None
    _class_lock = Lock()

    def __new__(cls) -> "ChatSessionStore":
        if cls._instance is None:
            with cls._class_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._init_store()
        return cls._instance

    def _init_store(self) -> None:
        self._lock = Lock()
        settings = get_settings()
        self._store_path = Path(settings.chat_sessions_path).resolve()
        self._store_path.parent.mkdir(parents=True, exist_ok=True)
        self._sessions: dict[str, ChatSession] = {}
        self._load_from_disk()

    def _load_from_disk(self) -> None:
        if not self._store_path.exists():
            return
        raw = json.loads(self._store_path.read_text(encoding="utf-8"))
        for item in raw.get("sessions", []):
            messages = [
                ChatHistoryMessage(role=m["role"], content=m["content"])
                for m in item.get("messages", [])
            ]
            session = ChatSession(
                session_id=item["session_id"],
                title=item["title"],
                created_at=item["created_at"],
                updated_at=item["updated_at"],
                messages=messages,
            )
            self._sessions[session.session_id] = session

    def _persist(self) -> None:
        payload = {
            "sessions": [
                {
                    **{k: v for k, v in asdict(s).items() if k != "messages"},
                    "messages": [{"role": m.role, "content": m.content} for m in s.messages],
                }
                for s in self._sessions.values()
            ]
        }
        self._store_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _now_iso(self) -> str:
        return datetime.now(UTC).isoformat()

    def create_session(self, title: str | None = None) -> ChatSession:
        with self._lock:
            session_id = str(uuid.uuid4())
            now = self._now_iso()
            session = ChatSession(
                session_id=session_id,
                title=title or "New chat",
                created_at=now,
                updated_at=now,
                messages=[],
            )
            self._sessions[session_id] = session
            self._persist()
            return session

    def list_sessions(self) -> list[ChatSession]:
        with self._lock:
            self._load_from_disk()
            return sorted(
                self._sessions.values(),
                key=lambda s: s.updated_at,
                reverse=True,
            )

    def get_session(self, session_id: str) -> ChatSession | None:
        with self._lock:
            self._load_from_disk()
            return self._sessions.get(session_id)

    def delete_session(self, session_id: str) -> bool:
        with self._lock:
            if session_id in self._sessions:
                del self._sessions[session_id]
                self._persist()
                return True
            return False

    def get_history(self, session_id: str) -> list[ChatHistoryMessage]:
        session = self.get_session(session_id)
        if session is None:
            return []
        return list(session.messages)

    def append_exchange(
        self,
        session_id: str,
        *,
        user_content: str,
        assistant_content: str,
        title_from_first_message: bool = False,
    ) -> ChatSession | None:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                return None

            if title_from_first_message and not session.messages:
                session.title = _truncate_title(user_content)

            session.messages.append(ChatHistoryMessage(role="user", content=user_content))
            session.messages.append(
                ChatHistoryMessage(role="assistant", content=assistant_content)
            )
            session.updated_at = self._now_iso()
            self._persist()
            return session

    def reset_for_tests(self) -> None:
        with self._lock:
            self._sessions.clear()
            if self._store_path.exists():
                self._store_path.unlink()

    @classmethod
    def reset_singleton(cls) -> None:
        with cls._class_lock:
            cls._instance = None


def _truncate_title(text: str, max_len: int = 48) -> str:
    cleaned = " ".join(text.strip().split())
    if len(cleaned) <= max_len:
        return cleaned or "New chat"
    return cleaned[: max_len - 3] + "..."


def get_chat_session_store() -> ChatSessionStore:
    return ChatSessionStore()

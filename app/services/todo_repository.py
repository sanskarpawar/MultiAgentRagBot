import json
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Lock

from app.config.settings import get_settings


@dataclass
class TodoItem:
    id: int
    title: str
    description: str
    completed: bool


class TodoRepository:
    """File-backed todo store shared by FastMCP server (subprocess) and the API process."""

    _instance: "TodoRepository | None" = None
    _class_lock = Lock()

    def __new__(cls) -> "TodoRepository":
        if cls._instance is None:
            with cls._class_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._init_store()
        return cls._instance

    def _init_store(self) -> None:
        self._store_lock = Lock()
        settings = get_settings()
        self._store_path = Path(settings.todo_store_path).resolve()
        self._store_path.parent.mkdir(parents=True, exist_ok=True)
        self._items: dict[int, TodoItem] = {}
        self._next_id = 1
        self._load_from_disk()

    def _load_from_disk(self) -> None:
        if not self._store_path.exists():
            return
        raw = json.loads(self._store_path.read_text(encoding="utf-8"))
        self._next_id = int(raw.get("next_id", 1))
        self._items = {
            int(item["id"]): TodoItem(
                id=int(item["id"]),
                title=item["title"],
                description=item.get("description", ""),
                completed=bool(item.get("completed", False)),
            )
            for item in raw.get("items", [])
        }

    def _persist(self) -> None:
        payload = {
            "next_id": self._next_id,
            "items": [asdict(item) for item in self._items.values()],
        }
        self._store_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def create(self, title: str, description: str = "") -> TodoItem:
        with self._store_lock:
            item = TodoItem(
                id=self._next_id,
                title=title,
                description=description,
                completed=False,
            )
            self._items[item.id] = item
            self._next_id += 1
            self._persist()
            return item

    def list_all(self) -> list[TodoItem]:
        with self._store_lock:
            self._load_from_disk()
            return list(self._items.values())

    def get(self, task_id: int) -> TodoItem | None:
        with self._store_lock:
            self._load_from_disk()
            return self._items.get(task_id)

    def update(
        self,
        task_id: int,
        *,
        title: str | None = None,
        description: str | None = None,
        completed: bool | None = None,
    ) -> TodoItem | None:
        with self._store_lock:
            self._load_from_disk()
            item = self._items.get(task_id)
            if item is None:
                return None
            if title is not None:
                item.title = title
            if description is not None:
                item.description = description
            if completed is not None:
                item.completed = completed
            self._persist()
            return item

    def delete(self, task_id: int) -> bool:
        with self._store_lock:
            self._load_from_disk()
            if task_id in self._items:
                del self._items[task_id]
                self._persist()
                return True
            return False

    def reset_for_tests(self) -> None:
        with self._store_lock:
            self._items.clear()
            self._next_id = 1
            if self._store_path.exists():
                self._store_path.unlink()


def get_todo_repository() -> TodoRepository:
    return TodoRepository()

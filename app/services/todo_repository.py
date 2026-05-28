from dataclasses import dataclass, field
from threading import Lock


@dataclass
class TodoItem:
    id: int
    title: str
    description: str
    completed: bool


class TodoRepository:
    """Shared in-memory todo store for REST APIs and FastMCP server."""

    _instance: "TodoRepository | None" = None
    _lock = Lock()

    def __new__(cls) -> "TodoRepository":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._init_store()
        return cls._instance

    def _init_store(self) -> None:
        self._items: dict[int, TodoItem] = {}
        self._next_id = 1
        self._store_lock = Lock()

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
            return item

    def list_all(self) -> list[TodoItem]:
        with self._store_lock:
            return list(self._items.values())

    def get(self, task_id: int) -> TodoItem | None:
        with self._store_lock:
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
            item = self._items.get(task_id)
            if item is None:
                return None
            if title is not None:
                item.title = title
            if description is not None:
                item.description = description
            if completed is not None:
                item.completed = completed
            return item

    def delete(self, task_id: int) -> bool:
        with self._store_lock:
            if task_id in self._items:
                del self._items[task_id]
                return True
            return False

    def reset_for_tests(self) -> None:
        with self._store_lock:
            self._items.clear()
            self._next_id = 1


def get_todo_repository() -> TodoRepository:
    return TodoRepository()

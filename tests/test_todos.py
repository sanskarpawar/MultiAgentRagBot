import pytest


class InMemoryMCPTodoClient:
    """Test double for MCP todo tools without spawning a subprocess."""

    def __init__(self) -> None:
        self._tasks: dict[int, dict] = {}
        self._next_id = 1

    async def create_task(self, title: str, description: str = "") -> dict:
        task = {
            "id": self._next_id,
            "title": title,
            "description": description,
            "completed": False,
        }
        self._tasks[self._next_id] = task
        self._next_id += 1
        return task

    async def list_tasks(self) -> dict:
        return {"tasks": list(self._tasks.values())}

    async def update_task(
        self,
        task_id: int,
        *,
        title: str | None = None,
        description: str | None = None,
        completed: bool | None = None,
    ) -> dict:
        task = self._tasks.get(task_id)
        if task is None:
            raise ValueError(f"Task {task_id} not found")
        if title is not None:
            task["title"] = title
        if description is not None:
            task["description"] = description
        if completed is not None:
            task["completed"] = completed
        return task

    async def delete_task(self, task_id: int) -> dict:
        if task_id not in self._tasks:
            raise ValueError(f"Task {task_id} not found")
        del self._tasks[task_id]
        return {"deleted": True, "task_id": task_id}

    async def call_tool(self, tool_name: str, arguments: dict | None = None):
        args = arguments or {}
        if tool_name == "create_task":
            return await self.create_task(args["title"], args.get("description", ""))
        if tool_name == "list_tasks":
            return await self.list_tasks()
        if tool_name == "update_task":
            return await self.update_task(**args)
        if tool_name == "delete_task":
            return await self.delete_task(args["task_id"])
        raise ValueError(tool_name)


@pytest.fixture
def mcp_todo_client(monkeypatch):
    client = InMemoryMCPTodoClient()
    monkeypatch.setattr(
        "app.services.mcp_todo_client.get_mcp_todo_client",
        lambda: client,
    )
    monkeypatch.setattr(
        "app.api.todos.get_mcp_todo_client",
        lambda: client,
    )
    return client


def test_todo_crud_via_mcp(client, auth_headers, mcp_todo_client):
    create = client.post(
        "/todos",
        headers=auth_headers,
        json={"title": "Buy milk", "description": "2% organic"},
    )
    assert create.status_code == 201
    task = create.json()
    assert task["title"] == "Buy milk"
    task_id = task["id"]

    listing = client.get("/todos", headers=auth_headers)
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    update = client.put(
        f"/todos/{task_id}",
        headers=auth_headers,
        json={"completed": True},
    )
    assert update.status_code == 200
    assert update.json()["completed"] is True

    delete = client.delete(f"/todos/{task_id}", headers=auth_headers)
    assert delete.status_code == 204

    listing_after = client.get("/todos", headers=auth_headers)
    assert listing_after.json() == []

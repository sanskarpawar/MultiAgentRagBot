"""FastMCP Todo server — shares in-memory store with REST /todos APIs."""

import sys
from pathlib import Path

from fastmcp import FastMCP

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.todo_repository import get_todo_repository

mcp = FastMCP("Todo Server")
repo = get_todo_repository()


@mcp.tool
def create_task(title: str, description: str = "") -> dict:
    """Create a new task."""
    item = repo.create(title=title, description=description)
    return {
        "id": item.id,
        "title": item.title,
        "description": item.description,
        "completed": item.completed,
    }


@mcp.tool
def list_tasks() -> dict:
    """List all tasks."""
    items = repo.list_all()
    return {
        "tasks": [
            {
                "id": item.id,
                "title": item.title,
                "description": item.description,
                "completed": item.completed,
            }
            for item in items
        ]
    }


@mcp.tool
def update_task(
    task_id: int,
    title: str | None = None,
    description: str | None = None,
    completed: bool | None = None,
) -> dict:
    """Update an existing task by id."""
    item = repo.update(
        task_id,
        title=title,
        description=description,
        completed=completed,
    )
    if item is None:
        raise ValueError(f"Task {task_id} not found")
    return {
        "id": item.id,
        "title": item.title,
        "description": item.description,
        "completed": item.completed,
    }


@mcp.tool
def delete_task(task_id: int) -> dict:
    """Delete a task by id."""
    if not repo.delete(task_id):
        raise ValueError(f"Task {task_id} not found")
    return {"deleted": True, "task_id": task_id}


if __name__ == "__main__":
    mcp.run()

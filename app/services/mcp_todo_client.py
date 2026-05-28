import json
import logging
import sys
from typing import Any

from fastmcp import Client

from app.config.settings import Settings, get_settings

logger = logging.getLogger(__name__)

# MCP tool names exposed by mcp/todo_server.py
MCP_CREATE_TASK = "create_task"
MCP_LIST_TASKS = "list_tasks"
MCP_UPDATE_TASK = "update_task"
MCP_DELETE_TASK = "delete_task"

VALID_TODO_TOOLS = {
    MCP_CREATE_TASK,
    MCP_LIST_TASKS,
    MCP_UPDATE_TASK,
    MCP_DELETE_TASK,
}


class MCPTodoClient:
    """Invokes FastMCP todo tools for all task CRUD operations."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    @property
    def _server_script(self) -> str:
        script = self._settings.mcp_todo_server_path
        if not script.exists():
            raise FileNotFoundError(f"MCP todo server not found at {script}")
        return str(script)

    async def call_tool(self, tool_name: str, arguments: dict[str, Any] | None = None) -> Any:
        if tool_name not in VALID_TODO_TOOLS:
            raise ValueError(f"Unknown MCP todo tool: {tool_name}")

        args = arguments or {}
        logger.info("MCP todo tool call: %s %s", tool_name, args)

        async with Client(self._server_script) as client:
            result = await client.call_tool(tool_name, args)

        return self._parse_tool_result(result)

    async def create_task(self, title: str, description: str = "") -> dict[str, Any]:
        return await self.call_tool(
            MCP_CREATE_TASK,
            {"title": title, "description": description},
        )

    async def list_tasks(self) -> dict[str, Any]:
        return await self.call_tool(MCP_LIST_TASKS, {})

    async def update_task(
        self,
        task_id: int,
        *,
        title: str | None = None,
        description: str | None = None,
        completed: bool | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"task_id": task_id}
        if title is not None:
            payload["title"] = title
        if description is not None:
            payload["description"] = description
        if completed is not None:
            payload["completed"] = completed
        return await self.call_tool(MCP_UPDATE_TASK, payload)

    async def delete_task(self, task_id: int) -> dict[str, Any]:
        return await self.call_tool(MCP_DELETE_TASK, {"task_id": task_id})

    def _parse_tool_result(self, result: Any) -> Any:
        if hasattr(result, "data") and result.data is not None:
            return result.data
        if hasattr(result, "structured_content") and result.structured_content is not None:
            return result.structured_content
        if hasattr(result, "content") and result.content:
            parts: list[str] = []
            for block in result.content:
                text = getattr(block, "text", None)
                parts.append(text if text is not None else str(block))
            combined = "\n".join(parts)
            try:
                return json.loads(combined)
            except json.JSONDecodeError:
                return combined
        return result


def get_mcp_todo_client() -> MCPTodoClient:
    return MCPTodoClient()

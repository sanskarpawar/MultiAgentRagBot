import json
import re

from app.agents.sk_factory import complete_chat
from app.config import Settings
from app.services.mcp_todo_client import (
    MCP_CREATE_TASK,
    MCP_DELETE_TASK,
    MCP_LIST_TASKS,
    MCP_UPDATE_TASK,
    MCPTodoClient,
)
from app.services.weather_service import WeatherService

TODO_SYSTEM_PROMPT = """You route todo requests to exactly one MCP tool. Respond with JSON only:
{"tool": "<tool_name>", "arguments": {...}}

Available MCP tools:
1. create_task — create a new task
   arguments: {"title": string, "description": string optional}
2. list_tasks — list all tasks
   arguments: {}
3. update_task — update task by id
   arguments: {"task_id": int, "title": string optional, "description": string optional, "completed": bool optional}
4. delete_task — delete task by id
   arguments: {"task_id": int}

Examples:
"Add a task to buy milk" -> {"tool": "create_task", "arguments": {"title": "Buy milk"}}
"I have an interview today at 5" -> {"tool": "create_task", "arguments": {"title": "Interview today at 5"}}
"Meeting with John at 3pm" -> {"tool": "create_task", "arguments": {"title": "Meeting with John at 3pm"}}
"Show all my tasks" -> {"tool": "list_tasks", "arguments": {}}
"Mark task 2 as done" -> {"tool": "update_task", "arguments": {"task_id": 2, "completed": true}}
"Delete task 3" -> {"tool": "delete_task", "arguments": {"task_id": 3}}

Default: if the user describes an event/reminder without explicit list/update/delete, use create_task with a short clear title.
"""

WEATHER_FORMAT_PROMPT = """Format the weather data as a concise natural language answer for the user."""


class ToolAgent:
    def __init__(
        self,
        settings: Settings,
        weather_service: WeatherService,
        mcp_todo_client: MCPTodoClient | None = None,
    ) -> None:
        self._settings = settings
        self._weather = weather_service
        self._mcp_todos = mcp_todo_client or MCPTodoClient(settings)

    async def handle_weather(self, rephrased_query: str) -> str:
        city = self._extract_city(rephrased_query) or self._settings.weather_city
        data = await self._weather.get_current(city)
        user_prompt = (
            f"User question: {rephrased_query}\n"
            f"Weather data: {json.dumps(data)}"
        )
        return await complete_chat(
            self._settings,
            system_prompt=WEATHER_FORMAT_PROMPT,
            user_prompt=user_prompt,
            temperature=0.2,
        )

    async def handle_todo(self, rephrased_query: str) -> str:
        """Route todo intent to FastMCP tools and return a natural-language answer."""
        tool_call = await self._plan_todo_tool(rephrased_query)
        tool_name = tool_call["tool"]
        arguments = tool_call.get("arguments", {})

        try:
            result = await self._mcp_todos.call_tool(tool_name, arguments)
        except Exception as exc:
            return f"Sorry, I could not complete the todo action via MCP: {exc}"

        return await complete_chat(
            self._settings,
            system_prompt=(
                "You are a todo assistant. Summarize the MCP tool result clearly for the user. "
                "Include task ids, titles, and status when listing or mutating tasks."
            ),
            user_prompt=(
                f"User request: {rephrased_query}\n"
                f"MCP tool called: {tool_name}\n"
                f"MCP tool result: {json.dumps(result)}"
            ),
            temperature=0.2,
        )

    async def _plan_todo_tool(self, rephrased_query: str) -> dict:
        raw = await complete_chat(
            self._settings,
            system_prompt=TODO_SYSTEM_PROMPT,
            user_prompt=f"User request:\n{rephrased_query}",
            temperature=0.0,
        )
        try:
            data = json.loads(raw)
            tool = data.get("tool")
            if tool in {MCP_CREATE_TASK, MCP_LIST_TASKS, MCP_UPDATE_TASK, MCP_DELETE_TASK}:
                return {"tool": tool, "arguments": data.get("arguments", {})}
        except json.JSONDecodeError:
            pass

        return self._fallback_todo_tool_plan(rephrased_query)

    def _fallback_todo_tool_plan(self, rephrased_query: str) -> dict:
        lowered = rephrased_query.lower()

        if any(word in lowered for word in ("list", "show", "all tasks", "my tasks")):
            return {"tool": MCP_LIST_TASKS, "arguments": {}}

        if "delete" in lowered or "remove" in lowered:
            task_id = self._extract_task_id(rephrased_query) or 1
            return {"tool": MCP_DELETE_TASK, "arguments": {"task_id": task_id}}

        if (
            "update" in lowered
            or "complete" in lowered
            or "mark" in lowered
            or "done" in lowered
        ):
            task_id = self._extract_task_id(rephrased_query) or 1
            completed = "complete" in lowered or "done" in lowered or "mark" in lowered
            return {
                "tool": MCP_UPDATE_TASK,
                "arguments": {"task_id": task_id, "completed": completed},
            }

        title = _extract_task_title(rephrased_query)
        return {"tool": MCP_CREATE_TASK, "arguments": {"title": title or "New task"}}


def _extract_task_title(rephrased_query: str) -> str:
    lowered = rephrased_query.lower().strip()
    title = rephrased_query.strip()

    for prefix in (
        "add task",
        "create task",
        "new task",
        "add a task",
        "create a task",
        "add to my todo",
        "add to my todos",
        "add to todo",
        "add that to my todo",
        "add this to my todo",
        "i need to add",
    ):
        if lowered.startswith(prefix):
            title = rephrased_query[len(prefix) :].strip(" :.-")
            break

    prefixes_to_strip = (
        r"^(please\s+)?(add|create|schedule|set)\s+(a\s+)?(task|todo|reminder)\s+(for\s+)?",
        r"^(i need to add|add)\s+(that|this)\s+to\s+(my\s+)?todo(s)?\s*",
    )
    for pattern in prefixes_to_strip:
        title = re.sub(pattern, "", title, flags=re.IGNORECASE).strip(" :.-")

    if len(title) > 120:
        title = title[:117] + "..."
    return title or "New task"

    def _extract_city(self, text: str) -> str | None:
        match = re.search(
            r"(?:weather in|weather for|in)\s+([A-Za-z\s]+)", text, re.IGNORECASE
        )
        if match:
            return match.group(1).strip()
        return None

    def _extract_task_id(self, text: str) -> int | None:
        match = re.search(r"\b(\d+)\b", text)
        if match:
            return int(match.group(1))
        return None

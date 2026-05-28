import json
import re
from pathlib import Path

from fastmcp import Client

from app.agents.sk_factory import complete_chat
from app.config import Settings
from app.services.weather_service import WeatherService

TODO_SYSTEM_PROMPT = """You manage todos via tools. Given the user request, respond with JSON only:
{"tool": "create_task"|"list_tasks"|"update_task"|"delete_task", "arguments": {...}}

Argument schemas:
- create_task: {"title": str, "description": str optional}
- list_tasks: {}
- update_task: {"task_id": int, "title": str optional, "description": str optional, "completed": bool optional}
- delete_task: {"task_id": int}
"""

WEATHER_FORMAT_PROMPT = """Format the weather data as a concise natural language answer for the user."""


class ToolAgent:
    def __init__(self, settings: Settings, weather_service: WeatherService) -> None:
        self._settings = settings
        self._weather = weather_service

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
        tool_call = await self._plan_todo_tool(rephrased_query)
        result = await self._invoke_mcp_tool(tool_call["tool"], tool_call.get("arguments", {}))
        return await complete_chat(
            self._settings,
            system_prompt="Summarize the todo operation result clearly for the user.",
            user_prompt=f"User request: {rephrased_query}\nTool result: {result}",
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
            if "tool" in data:
                return data
        except json.JSONDecodeError:
            pass

        lowered = rephrased_query.lower()
        if any(word in lowered for word in ("list", "show", "all tasks")):
            return {"tool": "list_tasks", "arguments": {}}
        if "delete" in lowered or "remove" in lowered:
            task_id = self._extract_task_id(rephrased_query) or 1
            return {"tool": "delete_task", "arguments": {"task_id": task_id}}
        if "update" in lowered or "complete" in lowered or "mark" in lowered:
            task_id = self._extract_task_id(rephrased_query) or 1
            completed = "complete" in lowered or "done" in lowered
            return {
                "tool": "update_task",
                "arguments": {"task_id": task_id, "completed": completed},
            }
        title = rephrased_query
        for prefix in ("add task", "create task", "new task", "add a task", "create a task"):
            if lowered.startswith(prefix):
                title = rephrased_query[len(prefix) :].strip(" :.-")
                break
        return {"tool": "create_task", "arguments": {"title": title or "New task"}}

    async def _invoke_mcp_tool(self, tool_name: str, arguments: dict) -> str:
        script_path = self._settings.mcp_todo_server_path
        if not script_path.exists():
            return f"MCP todo server not found at {script_path}"

        client_path = str(script_path)
        async with Client(client_path) as client:
            result = await client.call_tool(tool_name, arguments)
        if hasattr(result, "data") and result.data is not None:
            return json.dumps(result.data)
        if hasattr(result, "content") and result.content:
            parts = []
            for block in result.content:
                text = getattr(block, "text", None)
                parts.append(text if text is not None else str(block))
            return "\n".join(parts)
        return str(result)

    def _extract_city(self, text: str) -> str | None:
        match = re.search(r"(?:weather in|weather for|in)\s+([A-Za-z\s]+)", text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return None

    def _extract_task_id(self, text: str) -> int | None:
        match = re.search(r"\b(\d+)\b", text)
        if match:
            return int(match.group(1))
        return None

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import get_current_user
from app.schemas.todo import TodoCreate, TodoResponse, TodoUpdate
from app.services.mcp_todo_client import MCPTodoClient, get_mcp_todo_client

router = APIRouter(prefix="/todos", tags=["todos"])


def _task_to_response(data: dict[str, Any]) -> TodoResponse:
    return TodoResponse(
        id=int(data["id"]),
        title=str(data["title"]),
        description=str(data.get("description", "")),
        completed=bool(data.get("completed", False)),
    )


@router.post("", response_model=TodoResponse, status_code=status.HTTP_201_CREATED)
async def create_todo(
    _: Annotated[str, Depends(get_current_user)],
    body: TodoCreate,
    mcp_client: Annotated[MCPTodoClient, Depends(get_mcp_todo_client)],
) -> TodoResponse:
    try:
        result = await mcp_client.create_task(
            title=body.title,
            description=body.description,
        )
        return _task_to_response(result)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"MCP create_task failed: {exc}",
        ) from exc


@router.get("", response_model=list[TodoResponse])
async def list_todos(
    _: Annotated[str, Depends(get_current_user)],
    mcp_client: Annotated[MCPTodoClient, Depends(get_mcp_todo_client)],
) -> list[TodoResponse]:
    try:
        result = await mcp_client.list_tasks()
        tasks = result.get("tasks", []) if isinstance(result, dict) else []
        return [_task_to_response(task) for task in tasks]
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"MCP list_tasks failed: {exc}",
        ) from exc


@router.put("/{task_id}", response_model=TodoResponse)
async def update_todo(
    _: Annotated[str, Depends(get_current_user)],
    task_id: int,
    body: TodoUpdate,
    mcp_client: Annotated[MCPTodoClient, Depends(get_mcp_todo_client)],
) -> TodoResponse:
    try:
        result = await mcp_client.update_task(
            task_id,
            title=body.title,
            description=body.description,
            completed=body.completed,
        )
        return _task_to_response(result)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"MCP update_task failed: {exc}",
        ) from exc


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_todo(
    _: Annotated[str, Depends(get_current_user)],
    task_id: int,
    mcp_client: Annotated[MCPTodoClient, Depends(get_mcp_todo_client)],
) -> None:
    try:
        await mcp_client.delete_task(task_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"MCP delete_task failed: {exc}",
        ) from exc

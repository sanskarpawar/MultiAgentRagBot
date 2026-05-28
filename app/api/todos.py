from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import get_current_user
from app.schemas.todo import TodoCreate, TodoResponse, TodoUpdate
from app.services.todo_repository import TodoRepository, get_todo_repository

router = APIRouter(prefix="/todos", tags=["todos"])


def _to_response(item) -> TodoResponse:
    return TodoResponse(
        id=item.id,
        title=item.title,
        description=item.description,
        completed=item.completed,
    )


@router.post("", response_model=TodoResponse, status_code=status.HTTP_201_CREATED)
def create_todo(
    _: Annotated[str, Depends(get_current_user)],
    body: TodoCreate,
    repo: Annotated[TodoRepository, Depends(get_todo_repository)],
) -> TodoResponse:
    item = repo.create(title=body.title, description=body.description)
    return _to_response(item)


@router.get("", response_model=list[TodoResponse])
def list_todos(
    _: Annotated[str, Depends(get_current_user)],
    repo: Annotated[TodoRepository, Depends(get_todo_repository)],
) -> list[TodoResponse]:
    return [_to_response(item) for item in repo.list_all()]


@router.put("/{task_id}", response_model=TodoResponse)
def update_todo(
    _: Annotated[str, Depends(get_current_user)],
    task_id: int,
    body: TodoUpdate,
    repo: Annotated[TodoRepository, Depends(get_todo_repository)],
) -> TodoResponse:
    item = repo.update(
        task_id,
        title=body.title,
        description=body.description,
        completed=body.completed,
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return _to_response(item)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_todo(
    _: Annotated[str, Depends(get_current_user)],
    task_id: int,
    repo: Annotated[TodoRepository, Depends(get_todo_repository)],
) -> None:
    if not repo.delete(task_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

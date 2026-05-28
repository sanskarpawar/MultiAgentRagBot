from typing import Literal

from pydantic import BaseModel, Field


class ChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1)


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1)
    session_id: str | None = Field(
        default=None,
        description="Server-side session id. History is loaded from the session store.",
    )
    history: list[ChatHistoryMessage] = Field(
        default_factory=list,
        description="Optional client history; ignored when session_id is set.",
    )


class ChatResponse(BaseModel):
    answer: str
    intent: str
    rephrased_query: str
    session_id: str | None = None

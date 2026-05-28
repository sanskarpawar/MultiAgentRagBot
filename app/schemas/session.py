from pydantic import BaseModel, Field

from app.schemas.chat import ChatHistoryMessage


class SessionCreateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=120)


class SessionSummary(BaseModel):
    session_id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int


class SessionDetail(BaseModel):
    session_id: str
    title: str
    created_at: str
    updated_at: str
    messages: list[ChatHistoryMessage]

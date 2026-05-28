from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.config import Settings, get_settings
from app.dependencies import get_current_user
from app.orchestrator.parent import ParentOrchestrator
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chroma_service import ChromaService
from app.services.chat_session_store import ChatSessionStore, get_chat_session_store
from app.services.embedding_service import EmbeddingService
from app.services.weather_service import WeatherService

router = APIRouter(tags=["chat"])


def _get_orchestrator(settings: Settings) -> ParentOrchestrator:
    chroma = ChromaService(settings, EmbeddingService(settings))
    weather = WeatherService(settings)
    return ParentOrchestrator(settings, chroma, weather)


@router.post("/chat", response_model=ChatResponse)
async def chat(
    _: Annotated[str, Depends(get_current_user)],
    body: ChatRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    store: Annotated[ChatSessionStore, Depends(get_chat_session_store)],
) -> ChatResponse:
    session_id = body.session_id

    if session_id:
        session = store.get_session(session_id)
        if session is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found",
            )
        history = store.get_history(session_id)
    else:
        history = body.history

    orchestrator = _get_orchestrator(settings)
    result = await orchestrator.handle(body.query, history)

    if session_id:
        store.append_exchange(
            session_id,
            user_content=body.query,
            assistant_content=result.answer,
            title_from_first_message=True,
        )
        result.session_id = session_id
    else:
        result.session_id = None

    return result

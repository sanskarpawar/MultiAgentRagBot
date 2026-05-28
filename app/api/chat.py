from typing import Annotated

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.dependencies import get_current_user
from app.orchestrator.parent import ParentOrchestrator
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chroma_service import ChromaService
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
) -> ChatResponse:
    orchestrator = _get_orchestrator(settings)
    return await orchestrator.handle(body.query, body.history)

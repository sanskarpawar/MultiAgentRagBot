from app.agents.intent import Intent, IntentClassifier
from app.agents.rag_agent import RAGAgent
from app.agents.rephraser import QueryRephraser
from app.agents.tool_agent import ToolAgent
from app.config import Settings
from app.schemas.chat import ChatHistoryMessage, ChatResponse
from app.services.chroma_service import ChromaService
from app.services.weather_service import WeatherService


class ParentOrchestrator:
    def __init__(
        self,
        settings: Settings,
        chroma_service: ChromaService,
        weather_service: WeatherService,
    ) -> None:
        self._rephraser = QueryRephraser(settings)
        self._intent_classifier = IntentClassifier(settings)
        self._rag_agent = RAGAgent(settings, chroma_service)
        self._tool_agent = ToolAgent(settings, weather_service)

    async def handle(
        self,
        query: str,
        history: list[ChatHistoryMessage],
    ) -> ChatResponse:
        rephrased_query = await self._rephraser.rephrase(query, history)
        intent = await self._intent_classifier.classify(rephrased_query)

        if intent == Intent.FAQ:
            answer = await self._rag_agent.answer(rephrased_query)
        elif intent == Intent.WEATHER:
            answer = await self._tool_agent.handle_weather(rephrased_query)
        else:
            answer = await self._tool_agent.handle_todo(rephrased_query)

        return ChatResponse(
            answer=answer,
            intent=intent.value,
            rephrased_query=rephrased_query,
        )

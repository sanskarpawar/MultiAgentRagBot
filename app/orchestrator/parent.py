from app.agents.general_agent import GeneralAgent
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
        self._settings = settings
        self._chroma = chroma_service
        self._rephraser = QueryRephraser(settings)
        self._intent_classifier = IntentClassifier(settings)
        self._rag_agent = RAGAgent(settings, chroma_service)
        self._tool_agent = ToolAgent(settings, weather_service)
        self._general_agent = GeneralAgent(settings)

    async def handle(
        self,
        query: str,
        history: list[ChatHistoryMessage],
    ) -> ChatResponse:
        rephrased_query = await self._rephraser.rephrase(query, history)
        intent = await self._intent_classifier.classify(rephrased_query, history)

        if intent == Intent.FAQ:
            answer = await self._handle_faq(rephrased_query)
        elif intent == Intent.WEATHER:
            answer = await self._tool_agent.handle_weather(rephrased_query)
        elif intent == Intent.TODO:
            answer = await self._tool_agent.handle_todo(rephrased_query)
        else:
            answer = await self._general_agent.answer(rephrased_query, history)

        return ChatResponse(
            answer=answer,
            intent=intent.value,
            rephrased_query=rephrased_query,
        )

    async def _handle_faq(self, rephrased_query: str) -> str:
        if self._chroma.is_faq_collection_empty():
            return await self._rag_agent.answer_empty_index(rephrased_query)
        return await self._rag_agent.answer(rephrased_query)

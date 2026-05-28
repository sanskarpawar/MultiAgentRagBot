import logging
from typing import Optional

from openai import AsyncOpenAI

from app.config.llm_config import LLMConfig, LLMModelType
from app.config.settings import Settings, get_settings
from app.services.llm.openai_client_factory import create_async_openai_client

logger = logging.getLogger(__name__)

DEFAULT_TEMPERATURE = 0.7


class ChatOpenAIService:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        logger.setLevel(self._settings.log_level)
        self.async_client: AsyncOpenAI | None = None
        self.model_name: str = ""
        self.temperature = DEFAULT_TEMPERATURE

    def initialize_service(
        self,
        model_type: LLMModelType = LLMModelType.MINI,
        temperature: Optional[float] = None,
    ) -> None:
        try:
            self.temperature = temperature if temperature is not None else DEFAULT_TEMPERATURE
            self.initialize_chat_client(model_type)
        except Exception:
            logger.error("Error in initialize_service in ChatOpenAIService")
            raise

    def initialize_chat_client(self, model_type: LLMModelType = LLMModelType.MINI) -> None:
        try:
            if not model_type:
                raise ValueError("model_type is required")

            model_config = LLMConfig.get_model_config(model_type)
            self.model_name = (
                model_config["model_name"]
                if self._settings.use_apim
                else self._settings.openai_model
            )
            self.async_client = create_async_openai_client(self._settings, model_type)
        except Exception:
            logger.error("Error in initialize_chat_client in ChatOpenAIService")
            raise

    def get_async_client(self) -> AsyncOpenAI:
        if not self.async_client:
            raise RuntimeError("Chat client not initialized")
        return self.async_client

    def get_model_name(self) -> str:
        if not self.model_name:
            raise RuntimeError("Chat client not initialized")
        return self.model_name

    async def health_check(self) -> bool:
        if not self.async_client:
            return False
        try:
            response = await self.async_client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant."},
                    {"role": "user", "content": "hi"},
                ],
                temperature=0.0,
                max_tokens=5,
            )
            return response is not None
        except Exception:
            logger.error("Error in health_check in ChatOpenAIService")
            return False

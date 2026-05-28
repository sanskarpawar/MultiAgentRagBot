import logging
from typing import List

from openai import OpenAI

from app.config.llm_config import LLMConfig, LLMModelType
from app.config.settings import Settings, get_settings
from app.services.llm.openai_client_factory import create_sync_openai_client

logger = logging.getLogger(__name__)


class EmbeddingOpenAIService:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        logger.setLevel(self._settings.log_level)
        self.embedding_client: OpenAI | None = None

    def initialize_service(self) -> None:
        try:
            self.initialize_embedding_client()
        except Exception:
            logger.error("Error in initialize_service in EmbeddingOpenAIService")
            raise

    def initialize_embedding_client(self) -> None:
        try:
            self.embedding_client = create_sync_openai_client(
                self._settings, LLMModelType.EMBEDDING
            )
        except Exception:
            logger.error("Error in initialize_embedding_client in EmbeddingOpenAIService")
            raise

    def get_embedding_client(self) -> OpenAI:
        if not self.embedding_client:
            raise RuntimeError("Embedding client not initialized")
        return self.embedding_client

    def _embedding_model_id(self) -> str:
        if self._settings.use_apim:
            return LLMConfig.get_model_name(LLMModelType.EMBEDDING)
        return self._settings.embedding_model

    def generate_embeddings(self, text: str) -> List[float]:
        try:
            client = self.get_embedding_client()
            response = client.embeddings.create(
                model=self._embedding_model_id(),
                input=text,
            )
            return response.data[0].embedding
        except Exception:
            logger.error("Error in generate_embeddings in EmbeddingOpenAIService")
            raise

    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        try:
            if not texts:
                return []
            client = self.get_embedding_client()
            response = client.embeddings.create(
                model=self._embedding_model_id(),
                input=texts,
            )
            embeddings_by_index = {item.index: item.embedding for item in response.data}
            return [embeddings_by_index[i] for i in range(len(texts))]
        except Exception:
            logger.error("Error in generate_embeddings_batch in EmbeddingOpenAIService")
            raise

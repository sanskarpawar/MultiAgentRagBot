from app.config.settings import Settings
from app.services.llm.embedding_openai_service import EmbeddingOpenAIService


class EmbeddingService:
    """Creates embeddings only during FAQ upload ingestion."""

    def __init__(self, settings: Settings) -> None:
        self._openai_service = EmbeddingOpenAIService(settings)
        self._openai_service.initialize_service()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._openai_service.generate_embeddings_batch(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._openai_service.generate_embeddings(text)

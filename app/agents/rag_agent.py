from app.agents.sk_factory import complete_chat
from app.config import Settings
from app.services.chroma_service import ChromaService

FALLBACK_MESSAGE = "I could not find an answer in the uploaded FAQ data."

SYSTEM_PROMPT = """You are a FAQ assistant. Answer ONLY using the provided context.
If the context does not contain the answer, reply exactly: I could not find an answer in the uploaded FAQ data.
Do not use outside knowledge."""


class RAGAgent:
    def __init__(self, settings: Settings, chroma_service: ChromaService) -> None:
        self._settings = settings
        self._chroma = chroma_service

    async def answer(self, rephrased_query: str) -> str:
        hits = self._chroma.query_faq(rephrased_query)
        if not hits:
            return FALLBACK_MESSAGE

        relevant = [
            hit
            for hit in hits
            if hit["distance"] is None
            or hit["distance"] <= self._settings.rag_distance_threshold
        ]
        if not relevant:
            return FALLBACK_MESSAGE

        context_blocks = [f"[{index + 1}] {hit['document']}" for index, hit in enumerate(relevant)]
        context = "\n\n".join(context_blocks)
        user_prompt = f"Context:\n{context}\n\nQuestion:\n{rephrased_query}"
        answer = await complete_chat(
            self._settings,
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.1,
        )
        if not answer or "could not find an answer" in answer.lower():
            return FALLBACK_MESSAGE
        return answer

from app.agents.sk_factory import complete_chat
from app.config import Settings
from app.services.chroma_service import ChromaService

RAG_SYSTEM_PROMPT = """You are a FAQ assistant for **Hosting, DNS, and Networking** support. You receive candidate passages retrieved by semantic search from uploaded FAQ documents in that domain.

Each passage includes a relevance distance score (cosine distance — lower means more similar).

Your job:
1. Decide whether any passage actually answers the user's question.
2. If YES — answer using ONLY information from the relevant passages. Do not invent facts.
3. If NO — the passages are unrelated or insufficient. Politely explain that the uploaded FAQ does not contain an answer to this question. You may briefly mention what was retrieved only to show you searched. Suggest rephrasing or uploading more FAQ data. Do not make up policies.

Write a natural, helpful response in either case. Never use a canned one-line refusal."""

EMPTY_INDEX_SYSTEM_PROMPT = """You are a FAQ assistant. No FAQ documents have been uploaded yet (the knowledge base is empty).

Tell the user politely that FAQ data is not available yet and they should upload an XLSX file via POST /upload-faq first.
Keep the tone helpful and brief."""


class RAGAgent:
    def __init__(self, settings: Settings, chroma_service: ChromaService) -> None:
        self._settings = settings
        self._chroma = chroma_service

    async def answer(self, rephrased_query: str) -> str:
        hits = self._chroma.query_faq(
            rephrased_query,
            top_k=self._settings.rag_top_k,
        )

        if not hits:
            return await self._answer_no_retrieval(rephrased_query)

        candidates = self._select_candidates(hits)
        context = self._format_snippets(candidates)

        user_prompt = (
            f"Retrieved FAQ passages:\n{context}\n\n"
            f"User question:\n{rephrased_query}"
        )
        return await complete_chat(
            self._settings,
            system_prompt=RAG_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.2,
        )

    def _select_candidates(self, hits: list[dict]) -> list[dict]:
        """Pass retrieved chunks to the LLM; only drop clearly out-of-range scores."""
        threshold = self._settings.rag_distance_threshold
        if threshold <= 0:
            return hits
        return [
            hit
            for hit in hits
            if hit.get("distance") is None or hit["distance"] <= threshold
        ] or hits

    async def answer_with_context(self, rephrased_query: str) -> tuple[str, list[str]]:
        """Return (answer, raw_context_strings) for RAGAS evaluation."""
        hits = self._chroma.query_faq(
            rephrased_query,
            top_k=self._settings.rag_top_k,
        )

        if not hits:
            answer = await self._answer_no_retrieval(rephrased_query)
            return answer, []

        candidates = self._select_candidates(hits)
        contexts = [hit["document"] for hit in candidates]
        context = self._format_snippets(candidates)

        user_prompt = (
            f"Retrieved FAQ passages:\n{context}\n\n"
            f"User question:\n{rephrased_query}"
        )
        answer = await complete_chat(
            self._settings,
            system_prompt=RAG_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.2,
        )
        return answer, contexts

    async def answer_empty_index(self, rephrased_query: str) -> str:
        return await complete_chat(
            self._settings,
            system_prompt=EMPTY_INDEX_SYSTEM_PROMPT,
            user_prompt=f"User question:\n{rephrased_query}",
            temperature=0.2,
        )

    async def _answer_no_retrieval(self, rephrased_query: str) -> str:
        user_prompt = (
            f"User question:\n{rephrased_query}\n\n"
            "FAQ search results:\n(no passages retrieved from the index)"
        )
        return await complete_chat(
            self._settings,
            system_prompt=RAG_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.2,
        )

    def _format_snippets(self, hits: list[dict]) -> str:
        if not hits:
            return "(none)"
        blocks = []
        for index, hit in enumerate(hits, start=1):
            distance = hit.get("distance")
            score_note = f"distance={distance:.4f}" if distance is not None else "distance=unknown"
            blocks.append(f"[Passage {index} | {score_note}]\n{hit['document']}")
        return "\n\n".join(blocks)

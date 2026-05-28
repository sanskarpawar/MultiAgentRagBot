from app.agents.sk_factory import complete_chat
from app.config import Settings
from app.schemas.chat import ChatHistoryMessage

SYSTEM_PROMPT = """You are a query-rewriting utility. Your ONLY job is to rewrite the latest user message into one standalone utterance.

Rules:
- Do NOT answer the user.
- Do NOT respond as an assistant (no offers to help, no greetings back).
- Do NOT change the meaning or intent.
- If the message is already clear on its own (greetings, thanks, or a complete question), return it unchanged.
- Use chat history ONLY to resolve pronouns or missing context from earlier turns (e.g. "What about cancellation?" after discussing refunds).
- Output ONLY the rewritten text — no quotes, labels, or explanation."""


class QueryRephraser:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def rephrase(
        self,
        query: str,
        history: list[ChatHistoryMessage],
    ) -> str:
        stripped = query.strip()
        if not stripped:
            return query

        # No prior conversation — use the user's words as-is (no LLM rephrase).
        if not history:
            return stripped

        history_lines: list[str] = []
        for message in history[-6:]:
            role = "User" if message.role == "user" else "Assistant"
            history_lines.append(f"{role}: {message.content}")

        history_block = "\n".join(history_lines)
        user_prompt = (
            f"Prior conversation:\n{history_block}\n\n"
            f"Latest user message:\n{stripped}\n\n"
            "Standalone rewrite:"
        )
        result = await complete_chat(
            self._settings,
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.0,
        )
        cleaned = (result or "").strip().strip('"').strip("'")
        return cleaned if cleaned else stripped

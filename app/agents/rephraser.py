from app.agents.sk_factory import complete_chat
from app.config import Settings
from app.schemas.chat import ChatHistoryMessage

SYSTEM_PROMPT = """You rewrite follow-up user questions into standalone questions.
Use the chat history only when needed to resolve pronouns or missing context.
Return ONLY the rewritten question with no quotes or explanation."""


class QueryRephraser:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def rephrase(
        self,
        query: str,
        history: list[ChatHistoryMessage],
    ) -> str:
        history_lines: list[str] = []
        for message in history[-6:]:
            role = "User" if message.role == "user" else "Assistant"
            history_lines.append(f"{role}: {message.content}")

        history_block = "\n".join(history_lines) if history_lines else "(no prior messages)"
        user_prompt = (
            f"Chat history:\n{history_block}\n\n"
            f"Current user query:\n{query}\n\n"
            "Rewritten standalone query:"
        )
        result = await complete_chat(
            self._settings,
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )
        return result or query

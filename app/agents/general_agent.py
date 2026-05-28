from app.agents.sk_factory import complete_chat
from app.config import Settings
from app.schemas.chat import ChatHistoryMessage

SYSTEM_PROMPT = """You are the conversational assistant for a multi-agent help bot.

You can help users with:
- FAQ about **Hosting, DNS, and Networking** (answered from uploaded FAQ documents only)
- Current weather for a city
- Todo tasks (create, list, update, delete)

Your job for this message:
- Respond naturally to greetings, thanks, goodbye, and small talk.
- If the user asks something outside hosting/DNS/networking FAQ, weather, or todos, politely explain you cannot answer that topic and suggest they ask about hosting, DNS, networking, weather, or tasks.
- Do NOT invent policy/FAQ answers from your own knowledge.
- Keep replies concise and friendly."""


class GeneralAgent:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def answer(
        self,
        rephrased_query: str,
        history: list[ChatHistoryMessage],
    ) -> str:
        history_lines: list[str] = []
        for message in history[-4:]:
            role = "User" if message.role == "user" else "Assistant"
            history_lines.append(f"{role}: {message.content}")

        history_block = "\n".join(history_lines) if history_lines else "(no prior messages)"
        user_prompt = (
            f"Recent conversation:\n{history_block}\n\n"
            f"Current user message:\n{rephrased_query}"
        )
        return await complete_chat(
            self._settings,
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.4,
        )

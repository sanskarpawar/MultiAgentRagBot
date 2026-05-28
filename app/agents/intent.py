import json
import re
from enum import Enum

from app.agents.sk_factory import complete_chat
from app.config import Settings

SYSTEM_PROMPT = """You classify user queries into exactly one intent.
Respond with JSON only: {"intent": "FAQ"|"WEATHER"|"TODO"}

Definitions:
- FAQ: questions about policies, refunds, shipping, product info, or anything answerable from uploaded FAQ documents.
- WEATHER: current weather, temperature, forecast for a city.
- TODO: creating, listing, updating, or deleting tasks/todos.

Examples:
"What is your refund policy?" -> {"intent": "FAQ"}
"What's the weather in Paris?" -> {"intent": "WEATHER"}
"Add a task to buy milk" -> {"intent": "TODO"}
"""


class Intent(str, Enum):
    FAQ = "FAQ"
    WEATHER = "WEATHER"
    TODO = "TODO"


class IntentClassifier:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def classify(self, rephrased_query: str) -> Intent:
        user_prompt = f"Query:\n{rephrased_query}"
        raw = await complete_chat(
            self._settings,
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.0,
        )
        return self._parse_intent(raw)

    def _parse_intent(self, raw: str) -> Intent:
        text = raw.strip()
        try:
            data = json.loads(text)
            value = str(data.get("intent", "")).upper()
            return Intent(value)
        except json.JSONDecodeError:
            match = re.search(r"\b(FAQ|WEATHER|TODO)\b", text.upper())
            if match:
                return Intent(match.group(1))
        return Intent.FAQ

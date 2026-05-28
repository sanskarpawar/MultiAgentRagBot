import json
import re
from enum import Enum

from app.agents.sk_factory import complete_chat
from app.config import Settings
from app.schemas.chat import ChatHistoryMessage

# Parent orchestrator / supervisor: routes user messages to the right specialist agent.
SYSTEM_PROMPT = """You are the supervisor for a multi-agent help bot. Classify each user query into exactly one intent.
Respond with JSON only: {"intent": "FAQ"|"WEATHER"|"TODO"|"GENERAL"}

The uploaded FAQ knowledge base is about **Hosting, DNS, and Networking** (and their sub-topics). Route there whenever the user asks about those domains.

FAQ intent — use when the question relates to ANY of these (including sub-topics):
- **Hosting**: web hosting, shared/VPS/dedicated hosting, control panels, uptime, migrations, email hosting, storage/bandwidth
- **DNS**: DNS records (A, AAAA, CNAME, MX, TXT, NS), nameservers, TTL, propagation, zone files, DNSSEC, subdomain setup
- **Networking**: IP addresses, subnets, VPN, firewall, ports, routing, CDN, SSL/TLS certificates, HTTP/HTTPS, load balancers, latency, connectivity
- Legacy FAQ rows may also cover refunds, billing, or policies if phrased as product/support questions

WEATHER — current weather, temperature, or forecast for a city only.

TODO — tasks, reminders, appointments, or events to track (even without saying "todo"):
  "I have an interview at 5", "List my tasks", "Remind me to call mom".

GENERAL — ONLY pure greetings, thanks, goodbye, small talk, or topics clearly outside hosting/DNS/networking/weather/todos
  (e.g. sports, jokes, unrelated trivia). Do NOT use GENERAL for hosting/DNS/networking questions.

Priority rules:
1. Hosting / DNS / networking question -> FAQ (even if phrased vaguely)
2. Weather question -> WEATHER
3. Task / reminder / appointment -> TODO
4. Pure social greeting or unrelated chit-chat -> GENERAL

Examples:
"How do I add a CNAME record?" -> {"intent": "FAQ"}
"What is DNS propagation?" -> {"intent": "FAQ"}
"My SSL certificate is not working" -> {"intent": "FAQ"}
"Difference between shared and VPS hosting?" -> {"intent": "FAQ"}
"Configure nameservers for my domain" -> {"intent": "FAQ"}
"What is your refund policy?" -> {"intent": "FAQ"}
"What's the weather in Paris?" -> {"intent": "WEATHER"}
"Add a task to renew domain" -> {"intent": "TODO"}
"I have a call at 3pm about the server migration" -> {"intent": "TODO"}
"Hi" -> {"intent": "GENERAL"}
"Who won the world cup?" -> {"intent": "GENERAL"}
"""

_IMPLICIT_TODO_PATTERN = re.compile(
    r"""
    \b(
        interview|meeting|appointment|deadline|reminder|
        i\s+have\s+an?|i\s+need\s+to|i\s+must|i'?ve\s+got|
        don'?t\s+forget|remember\s+to|schedule|submit\s+by|
        pick\s+up|call\s+|buy\s+|finish\s+
    )\b
    |
    \b(
        today\s+at|tomorrow\s+at|at\s+\d{1,2}|\
        \d{1,2}\s*(?:am|pm)|this\s+(?:morning|afternoon|evening)
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

_FAQ_DOMAIN_PATTERN = re.compile(
    r"""
    \b(
        hosting|host\b|web\s*host|shared\s+hosting|vps|dedicated\s+server|
        dns|domain\s+name|nameserver|name\s+server|zone\s+file|dnssec|
        cname|a\s+record|aaaa|mx\s+record|txt\s+record|\bns\s+record\b|ttl|
        propagat(e|ion)|subdomain|registrar|whois|
        networking|network\b|firewall|subnet|dhcp|nat\b|vpn\b|
        ssl|tls|certificate|https?|cdn\b|load\s+balanc|
        ip\s+address|ipv4|ipv6|port\s+forward|routing|
        website\b|web\s+server|uptime|bandwidth|control\s+panel|
        cpanel|plesk|cloudflare|route\s*53|bind\b
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

_WEATHER_PATTERN = re.compile(
    r"\b(weather|temperature|forecast|rain|humidity|how\s+hot|how\s+cold)\b",
    re.IGNORECASE,
)

_GREETING_ONLY = re.compile(
    r"^(hi|hello|hey|thanks|thank\s+you|bye|goodbye|good\s+(morning|afternoon|evening))[!.\s]*$",
    re.IGNORECASE,
)


class Intent(str, Enum):
    FAQ = "FAQ"
    WEATHER = "WEATHER"
    TODO = "TODO"
    GENERAL = "GENERAL"


class IntentClassifier:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def classify(
        self,
        rephrased_query: str,
        history: list[ChatHistoryMessage] | None = None,
    ) -> Intent:
        if _GREETING_ONLY.match(rephrased_query.strip()):
            return Intent.GENERAL

        if _WEATHER_PATTERN.search(rephrased_query) and not _FAQ_DOMAIN_PATTERN.search(
            rephrased_query
        ):
            return Intent.WEATHER

        if _looks_like_faq_domain(rephrased_query):
            return Intent.FAQ

        if _looks_like_implicit_todo(rephrased_query):
            return Intent.TODO

        history_block = _format_history(history)
        user_prompt = f"Query:\n{rephrased_query}"
        if history_block:
            user_prompt = f"Recent conversation:\n{history_block}\n\n{user_prompt}"

        raw = await complete_chat(
            self._settings,
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.0,
        )
        intent = self._parse_intent(raw)

        if intent == Intent.GENERAL and _looks_like_faq_domain(rephrased_query):
            return Intent.FAQ
        if intent == Intent.GENERAL and _looks_like_implicit_todo(rephrased_query):
            return Intent.TODO

        return intent

    def _parse_intent(self, raw: str) -> Intent:
        text = raw.strip()
        try:
            data = json.loads(text)
            value = str(data.get("intent", "")).upper()
            return Intent(value)
        except json.JSONDecodeError:
            match = re.search(r"\b(FAQ|WEATHER|TODO|GENERAL)\b", text.upper())
            if match:
                return Intent(match.group(1))
        return Intent.GENERAL


def _looks_like_faq_domain(text: str) -> bool:
    if _FAQ_DOMAIN_PATTERN.search(text):
        if _WEATHER_PATTERN.search(text) and not re.search(
            r"\b(host|dns|domain|ssl|server|hosting)\b", text, re.I
        ):
            return False
        return True
    return False


def _looks_like_implicit_todo(text: str) -> bool:
    lowered = text.lower().strip()
    if _GREETING_ONLY.match(lowered):
        return False
    if _looks_like_faq_domain(text):
        return False
    if _IMPLICIT_TODO_PATTERN.search(lowered):
        if _WEATHER_PATTERN.search(lowered):
            return False
        if re.match(r"^(what|how|why|when|where|who|is|are|can|do|does)\b", lowered):
            return False
        return True
    return False


def _format_history(history: list[ChatHistoryMessage] | None) -> str:
    if not history:
        return ""
    lines: list[str] = []
    for message in history[-4:]:
        role = "User" if message.role == "user" else "Assistant"
        lines.append(f"{role}: {message.content}")
    return "\n".join(lines)

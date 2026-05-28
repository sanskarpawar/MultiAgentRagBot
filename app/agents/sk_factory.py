from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import (
    OpenAIChatCompletion,
    OpenAIChatPromptExecutionSettings,
)
from semantic_kernel.contents import ChatHistory, ChatMessageContent
from semantic_kernel.contents.utils.author_role import AuthorRole

from app.config import Settings

_kernel: Kernel | None = None


def get_kernel(settings: Settings) -> Kernel:
    global _kernel
    if _kernel is None:
        kernel = Kernel()
        kernel.add_service(
            OpenAIChatCompletion(
                ai_model_id=settings.openai_model,
                api_key=settings.openai_api_key,
            )
        )
        _kernel = kernel
    return _kernel


def reset_kernel_for_tests() -> None:
    global _kernel
    _kernel = None


async def complete_chat(
    settings: Settings,
    *,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
) -> str:
    kernel = get_kernel(settings)
    chat_service = kernel.get_service(type=OpenAIChatCompletion)
    history = ChatHistory()
    history.add_message(ChatMessageContent(role=AuthorRole.SYSTEM, content=system_prompt))
    history.add_message(ChatMessageContent(role=AuthorRole.USER, content=user_prompt))

    settings_exec = OpenAIChatPromptExecutionSettings(temperature=temperature)
    response = await chat_service.get_chat_message_contents(
        chat_history=history,
        settings=settings_exec,
    )
    if not response:
        return ""
    return str(response[0].content).strip()

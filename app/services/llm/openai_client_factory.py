from openai import AsyncOpenAI, OpenAI

from app.config.llm_config import LLMConfig, LLMModelType
from app.config.settings import Settings


def _apim_default_query(model_config: dict[str, str]) -> dict[str, str]:
    return {
        "api-version": model_config["api_version"],
        "deployment-name": model_config["model_name"],
    }


def _apim_default_headers(settings: Settings) -> dict[str, str]:
    return {"Ocp-Apim-Subscription-Key": settings.apim_subscription_key}


def create_sync_openai_client(settings: Settings, model_type: LLMModelType) -> OpenAI:
    if settings.use_apim:
        if not settings.apim_subscription_key:
            raise ValueError("APIM_SUBSCRIPTION_KEY is not set, check environment variables.")
        model_config = LLMConfig.get_model_config(model_type)
        return OpenAI(
            base_url=model_config["endpoint"],
            api_key=settings.apim_subscription_key,
            default_query=_apim_default_query(model_config),
            default_headers=_apim_default_headers(settings),
        )

    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY is not set, check environment variables.")
    return OpenAI(api_key=settings.openai_api_key)


def create_async_openai_client(settings: Settings, model_type: LLMModelType) -> AsyncOpenAI:
    if settings.use_apim:
        if not settings.apim_subscription_key:
            raise ValueError("APIM_SUBSCRIPTION_KEY is not set, check environment variables.")
        model_config = LLMConfig.get_model_config(model_type)
        return AsyncOpenAI(
            base_url=model_config["endpoint"],
            api_key=settings.apim_subscription_key,
            default_query=_apim_default_query(model_config),
            default_headers=_apim_default_headers(settings),
        )

    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY is not set, check environment variables.")
    return AsyncOpenAI(api_key=settings.openai_api_key)

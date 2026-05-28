from enum import Enum

from app.config.settings import Settings, get_settings


class LLMModelType(str, Enum):
    MINI = "mini"
    EMBEDDING = "embedding"


def _build_models(settings: Settings) -> dict[LLMModelType, dict[str, str]]:
    base = settings.apim_base_url.rstrip("/")
    return {
        LLMModelType.MINI: {
            "model_name": "gpt-4.1-mini",
            "endpoint": f"{base}/",
            "api_version": settings.azure_openai_api_version,
            "azure_endpoint": settings.azure_openai_endpoint,
            "azure_api_key": settings.azure_openai_api_key,
        },
        LLMModelType.EMBEDDING: {
            "model_name": "embedding",
            "endpoint": f"{base}/",
            "api_version": settings.azure_openai_embedding_api_version,
            "azure_endpoint": settings.azure_openai_endpoint,
            "azure_api_key": settings.azure_openai_api_key,
        },
    }


class LLMConfig:
    @staticmethod
    def get_model_config(model_type: LLMModelType) -> dict[str, str]:
        settings = get_settings()
        models = _build_models(settings)
        if model_type not in models:
            raise ValueError(f"Unknown model type: {model_type}")
        return models[model_type]

    @staticmethod
    def get_model_name(model_type: LLMModelType) -> str:
        return LLMConfig.get_model_config(model_type)["model_name"]

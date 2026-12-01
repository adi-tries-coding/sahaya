from backend.core.config import get_settings
from backend.services.llm.ollama import OllamaProvider
from backend.services.llm.template import TemplateLLMProvider


def get_llm_provider():
    settings = get_settings()
    if settings.llm_provider in {"ollama", "auto"}:
        return OllamaProvider()
    return TemplateLLMProvider()

"""The AI provider shared by every module. ``lru_cache`` only avoids building it every time: it is
not a Singleton, because several threads could build it at the same time (harmless: no state)."""

from functools import lru_cache

from django.conf import settings

from modules.shared_kernel.ports.outbound.language_model import LanguageModel

from .openai_compatible import OpenAICompatibleLanguageModel


@lru_cache(maxsize=1)
def language_model() -> LanguageModel:
    return OpenAICompatibleLanguageModel(
        base_url=settings.LLM_BASE_URL,
        api_key=settings.LLM_API_KEY,
        model=settings.LLM_MODEL,
        timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        session_header=settings.LLM_SESSION_HEADER,
    )

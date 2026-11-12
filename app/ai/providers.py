
import os

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

from app.config import get_settings


class LLMProviderFactory:
    _instances: dict[str, BaseChatModel] = {}

    @classmethod
    def create(
        cls,
        provider: str,
        model: str,
        temperature: float = 0.3,
        max_tokens: int = 4000,
        **kwargs,
    ) -> BaseChatModel:
        reasoning_effort = kwargs.get("reasoning_effort")
        cache_key = f"{provider}:{model}:{temperature}:{max_tokens}:{reasoning_effort}"
        if provider != "ollama" and cache_key in cls._instances:
            return cls._instances[cache_key]

        settings = get_settings()

        if provider == "openai":
            api_key = kwargs.get("api_key") or settings.ai.openai_api_key
            if not api_key:
                raise ValueError("OpenAI API key not configured")
            llm = ChatOpenAI(
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                api_key=(
                    api_key.get_secret_value() if hasattr(api_key, "get_secret_value") else api_key
                ),
                **kwargs,
            )
        elif provider == "anthropic":
            api_key = kwargs.get("api_key") or settings.ai.anthropic_api_key
            if not api_key:
                raise ValueError("Anthropic API key not configured")
            llm = ChatAnthropic(
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                api_key=(
                    api_key.get_secret_value() if hasattr(api_key, "get_secret_value") else api_key
                ),
                **kwargs,
            )
        elif provider == "ollama":
            base_url = kwargs.pop("base_url", None) or settings.ai.ollama_base_url
            llm = ChatOllama(
                model=model,
                temperature=temperature,
                num_predict=max_tokens,
                repeat_penalty=1.1,
                base_url=base_url,
                **kwargs,
            )
        elif provider == "opencode":
            api_key = (
                kwargs.pop("api_key", None)
                or settings.ai.opencode_api_key
                or os.getenv("OPENCODE_API_KEY")
            )
            base_url = kwargs.pop("base_url", None) or settings.ai.opencode_base_url or os.getenv(
                "OPENCODE_BASE_URL",
            )
            if not api_key:
                raise ValueError("OpenCode API key not configured")
            if not base_url:
                raise ValueError("OpenCode base URL not configured")
            kwargs.pop("reasoning_effort", None)
            headers = dict(kwargs.pop("default_headers", None) or {})
            headers.setdefault("x-opencode-session", kwargs.pop("session_id", "agent-news"))
            headers.setdefault("User-Agent", "agent-news/1.0")
            llm = ChatOpenAI(
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                api_key=(
                    api_key.get_secret_value() if hasattr(api_key, "get_secret_value") else api_key
                ),
                base_url=base_url.rstrip("/"),
                reasoning_effort=(
                    reasoning_effort or settings.ai.opencode_reasoning_effort
                ),
                default_headers=headers,
                **kwargs,
            )
        else:
            raise ValueError(f"Unknown provider: {provider}")

        if provider != "ollama":
            cls._instances[cache_key] = llm
        return llm

    @classmethod
    def get_default(cls) -> BaseChatModel:
        settings = get_settings()
        return cls.create(
            provider=settings.ai.default_provider,
            model=settings.ai.default_model,
            temperature=settings.ai.temperature,
            max_tokens=settings.ai.max_tokens,
        )

    @classmethod
    def clear_cache(cls) -> None:
        cls._instances.clear()

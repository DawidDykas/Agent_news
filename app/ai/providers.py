"""LangChain chat-model provider factory backed by an enum dispatch table."""

import enum
import os
from collections.abc import Callable

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

from app.config import Settings, get_settings


class ProviderNotConfiguredError(ValueError):
    """Raised when a provider is selected but its API key is missing.

    The failure is permanent for the current configuration, so workers must
    not retry it.
    """


class LLMProvider(enum.StrEnum):
    """Chat-model providers supported by :class:`LLMProviderFactory`."""

    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    OPENCODE = "opencode"


def provider_is_configured(provider: LLMProvider | str, settings: Settings) -> bool:
    """Report whether the provider has an API key (or base URL) to call.

    :param provider: Provider identifier or enum member.
    :param settings: Application settings holding the credentials.
    :returns: ``True`` when a request could be attempted.
    :rtype: bool
    :raises ValueError: If the provider identifier is not supported.
    """
    resolved = LLMProvider(str(provider))
    credentials = {
        LLMProvider.OPENAI: settings.ai.openai_api_key,
        LLMProvider.ANTHROPIC: settings.ai.anthropic_api_key,
        LLMProvider.OPENCODE: settings.ai.opencode_api_key,
    }
    return bool(credentials[resolved])


def _api_key_value(api_key: object) -> object:
    """Return a plain API key string from a secret wrapper or raw value.

    :param api_key: Secret value, plain string or ``None``.
    :returns: The unwrapped key value.
    :rtype: object
    """
    return api_key.get_secret_value() if hasattr(api_key, "get_secret_value") else api_key


def _build_openai(
    settings: Settings,
    model: str,
    temperature: float,
    max_tokens: int,
    kwargs: dict,
) -> BaseChatModel:
    """Build an OpenAI chat client.

    :param settings: Application settings used for the default API key.
    :param model: Model identifier.
    :param temperature: Sampling temperature.
    :param max_tokens: Maximum response tokens.
    :param kwargs: Extra arguments forwarded to ``ChatOpenAI``.
    :returns: Configured chat model.
    :rtype: BaseChatModel
    :raises ProviderNotConfiguredError: If no OpenAI API key is configured.
    """
    api_key = kwargs.pop("api_key", None) or settings.ai.openai_api_key
    if not api_key:
        raise ProviderNotConfiguredError("OpenAI API key not configured")
    return ChatOpenAI(
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        api_key=_api_key_value(api_key),
        **kwargs,
    )


def _build_anthropic(
    settings: Settings,
    model: str,
    temperature: float,
    max_tokens: int,
    kwargs: dict,
) -> BaseChatModel:
    """Build an Anthropic chat client.

    :param settings: Application settings used for the default API key.
    :param model: Model identifier.
    :param temperature: Sampling temperature.
    :param max_tokens: Maximum response tokens.
    :param kwargs: Extra arguments forwarded to ``ChatAnthropic``.
    :returns: Configured chat model.
    :rtype: BaseChatModel
    :raises ProviderNotConfiguredError: If no Anthropic API key is configured.
    """
    api_key = kwargs.pop("api_key", None) or settings.ai.anthropic_api_key
    if not api_key:
        raise ProviderNotConfiguredError("Anthropic API key not configured")
    return ChatAnthropic(
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        api_key=_api_key_value(api_key),
        **kwargs,
    )


def _build_opencode(
    settings: Settings,
    model: str,
    temperature: float,
    max_tokens: int,
    kwargs: dict,
) -> BaseChatModel:
    """Build an OpenAI-compatible OpenCode chat client.

    :param settings: Application settings used for credentials and the base URL.
    :param model: Model identifier.
    :param temperature: Sampling temperature.
    :param max_tokens: Maximum response tokens.
    :param kwargs: Extra arguments such as ``api_key``, ``base_url`` or ``session_id``.
    :returns: Configured chat model.
    :rtype: BaseChatModel
    :raises ValueError: If the API key or base URL is missing.
    """
    api_key = (
        kwargs.pop("api_key", None)
        or settings.ai.opencode_api_key
        or os.getenv("OPENCODE_API_KEY")
    )
    base_url = kwargs.pop("base_url", None) or settings.ai.opencode_base_url or os.getenv(
        "OPENCODE_BASE_URL",
    )
    if not api_key:
        raise ProviderNotConfiguredError("OpenCode API key not configured")
    if not base_url:
        raise ValueError("OpenCode base URL not configured")
    reasoning_effort = kwargs.pop("reasoning_effort", None)
    headers = dict(kwargs.pop("default_headers", None) or {})
    headers.setdefault("x-opencode-session", kwargs.pop("session_id", "agent-news"))
    headers.setdefault("User-Agent", "agent-news/1.0")
    return ChatOpenAI(
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        api_key=_api_key_value(api_key),
        base_url=base_url.rstrip("/"),
        reasoning_effort=(reasoning_effort or settings.ai.opencode_reasoning_effort),
        default_headers=headers,
        **kwargs,
    )


_PROVIDER_BUILDERS: dict[
    LLMProvider,
    Callable[[Settings, str, float, int, dict], BaseChatModel],
] = {
    LLMProvider.OPENAI: _build_openai,
    LLMProvider.ANTHROPIC: _build_anthropic,
    LLMProvider.OPENCODE: _build_opencode,
}


class LLMProviderFactory:
    """Create and cache LangChain chat models for each supported provider."""

    _instances: dict[str, BaseChatModel] = {}

    @classmethod
    def create(
        cls,
        provider: str,
        model: str,
        temperature: float = 0.3,
        max_tokens: int = 4000,
        **kwargs: object,
    ) -> BaseChatModel:
        """Create or reuse a chat model for the requested provider.

        :param provider: Provider identifier; unknown values raise ``ValueError``.
        :param model: Model identifier.
        :param temperature: Sampling temperature.
        :param max_tokens: Maximum response tokens.
        :param kwargs: Provider-specific overrides such as ``api_key``,
            ``base_url`` or ``reasoning_effort``.
        :returns: Cached or newly created chat model.
        :rtype: BaseChatModel
        :raises ValueError: If the provider is unknown.
        :raises ProviderNotConfiguredError: If the credentials are missing.
        """
        try:
            provider_enum = LLMProvider(provider)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Unknown provider: {provider}") from exc

        reasoning_effort = kwargs.get("reasoning_effort")
        cache_key = f"{provider_enum.value}:{model}:{temperature}:{max_tokens}:{reasoning_effort}"
        if cache_key in cls._instances:
            return cls._instances[cache_key]

        settings = get_settings()
        llm = _PROVIDER_BUILDERS[provider_enum](
            settings,
            model,
            temperature,
            max_tokens,
            kwargs,
        )

        cls._instances[cache_key] = llm
        return llm

    @classmethod
    def get_default(cls) -> BaseChatModel:
        """Create the model configured as the application default.

        :returns: Default chat model.
        :rtype: BaseChatModel
        :raises ValueError: If the configured provider is unsupported.
        :raises ProviderNotConfiguredError: If the credentials are missing.
        """
        settings = get_settings()
        return cls.create(
            provider=settings.ai.default_provider,
            model=settings.ai.default_model,
            temperature=settings.ai.temperature,
            max_tokens=settings.ai.max_tokens,
        )

    @classmethod
    def clear_cache(cls) -> None:
        """Drop every cached model instance."""
        cls._instances.clear()

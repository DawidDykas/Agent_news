"""LLM provider factory construction."""

import pytest

from app.ai.providers import LLMProvider, LLMProviderFactory


@pytest.fixture(autouse=True)
def _clear_provider_cache():
    """Isolate tests from the factory cache."""
    LLMProviderFactory._instances.clear()
    yield
    LLMProviderFactory._instances.clear()


def test_provider_enum_values() -> None:
    """Expose the supported providers as enum values."""
    assert {provider.value for provider in LLMProvider} == {
        "openai",
        "anthropic",
        "opencode",
    }


def test_openai_accepts_explicit_api_key() -> None:
    """Forward an explicit key without duplicating the constructor argument."""
    model = LLMProviderFactory.create("openai", model="gpt-4o", api_key="test-key")

    assert type(model).__name__ == "ChatOpenAI"


def test_anthropic_accepts_explicit_api_key() -> None:
    """Forward an explicit key without duplicating the constructor argument."""
    model = LLMProviderFactory.create(
        "anthropic", model="claude-3-haiku", api_key="test-key"
    )

    assert type(model).__name__ == "ChatAnthropic"


def test_opencode_requires_base_url() -> None:
    """Build the OpenAI-compatible client with an explicit endpoint."""
    model = LLMProviderFactory.create(
        "opencode",
        model="test",
        api_key="test-key",
        base_url="https://example.com/v1",
    )

    assert type(model).__name__ == "ChatOpenAI"


def test_unknown_provider_raises() -> None:
    """Reject unknown provider names."""
    with pytest.raises(ValueError):
        LLMProviderFactory.create("unknown", model="test")


def test_ollama_provider_is_rejected() -> None:
    """Reject the removed Ollama provider."""
    with pytest.raises(ValueError):
        LLMProviderFactory.create("ollama", model="llama3.1")

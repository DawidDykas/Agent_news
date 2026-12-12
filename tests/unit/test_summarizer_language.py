"""The summarizer must honour the requested output language."""

import json
from types import SimpleNamespace

from langchain_core.runnables import RunnableLambda

from app.ai.summarizer import Summarizer

PAYLOAD = {
    "summary": "One fact. Two facts. Three facts. Four facts.",
    "key_points": ["First point.", "Second point.", "Third point."],
    "sentiment": "neutral",
}
POLISH_MARKERS = ("polskich przyimków", "polski szyk", "polskiego dziennikarza")
ARTICLE = "A headline about an event. " * 20


def _summarizer(language: str) -> tuple[Summarizer, list[str]]:
    summarizer = Summarizer.__new__(Summarizer)
    summarizer.requested_language = language
    prompts: list[str] = []

    def _respond(messages):
        prompts.append(str(messages))
        return SimpleNamespace(content=json.dumps(PAYLOAD))

    summarizer.llm = RunnableLambda(_respond)
    return summarizer, prompts


async def test_english_output_skips_the_polish_editor() -> None:
    summarizer, prompts = _summarizer("en")

    await summarizer.summarize("A headline", ARTICLE)

    assert len(prompts) == 1, "the Polish editor pass must not run for English"
    assert not any(marker in prompts[0] for marker in POLISH_MARKERS)


async def test_polish_output_runs_the_editor_and_mentions_polish_style() -> None:
    summarizer, prompts = _summarizer("pl")

    await summarizer.summarize("A headline", ARTICLE)

    assert len(prompts) == 2, "Polish output is reviewed by the language editor"
    assert "polskiego dziennikarza" in prompts[1]

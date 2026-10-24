from typing import TYPE_CHECKING

from langchain_core.output_parsers import JsonOutputParser
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel, Field

from app.ai.prompts import (
    combine_prompt,
    key_points_prompt,
    map_reduce_prompt,
    sentiment_prompt,
    summarization_prompt,
)
from app.ai.providers import LLMProviderFactory
from app.config import get_settings

if TYPE_CHECKING:
    from langchain_core.runnables import Runnable


class SummaryResult(BaseModel):
    summary: str = Field(description="Streszczenie 2-3 akapity")
    key_points: list[str] = Field(min_length=1, max_length=5, description="Kluczowe punkty")
    sentiment: str = Field(pattern="^(positive|negative|neutral)$", description="Sentyment")


class Summarizer:
    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
    ) -> None:
        self.settings = get_settings()
        self.provider = provider or self.settings.ai.default_provider
        self.model = model or self.settings.ai.default_model
        self.llm = LLMProviderFactory.create(
            provider=self.provider,
            model=self.model,
            temperature=self.settings.ai.temperature,
            max_tokens=self.settings.ai.max_tokens,
        )
        self.parser = JsonOutputParser(pydantic_object=SummaryResult)
        self.chain: Runnable = summarization_prompt | self.llm | self.parser
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=3000,
            chunk_overlap=200,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    async def summarize(
        self,
        title: str,
        content: str,
    ) -> dict:
        if len(content) <= 3000:
            return await self._summarize_direct(title, content)
        return await self._summarize_map_reduce(title, content)

    async def _summarize_direct(self, title: str, content: str) -> dict:
        result = await (summarization_prompt | self.llm).ainvoke(
            {
                "title": title,
                "content": content,
            },
        )
        return self._parse_result(result.content)

    async def _summarize_map_reduce(self, title: str, content: str) -> dict:
        chunks = self.text_splitter.split_text(content)
        chunk_summaries = []

        for chunk in chunks:
            result = await (map_reduce_prompt | self.llm).ainvoke(
                {
                    "content": chunk,
                },
            )
            chunk_summaries.append(result.content)

        combined = "\n\n---\n\n".join(chunk_summaries)
        result = await (combine_prompt | self.llm).ainvoke(
            {
                "title": title,
                "summaries": combined,
            },
        )
        return self._parse_result(result.content)

    def _parse_result(self, text: str) -> dict:
        import json

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {
                "summary": text[:500],
                "key_points": [],
                "sentiment": "neutral",
            }

    async def extract_key_points(self, title: str, content: str) -> list[str]:
        result = await (key_points_prompt | self.llm).ainvoke(
            {
                "title": title,
                "content": content[:8000],
            },
        )
        import json

        try:
            return json.loads(result.content)
        except json.JSONDecodeError:
            return []

    async def analyze_sentiment(self, title: str, content: str) -> str:
        result = await (sentiment_prompt | self.llm).ainvoke(
            {
                "title": title,
                "content": content[:8000],
            },
        )
        sentiment = result.content.strip().lower()
        if sentiment not in ("positive", "negative", "neutral"):
            return "neutral"
        return sentiment


async def summarize_article(
    title: str,
    content: str,
    provider: str | None = None,
    model: str | None = None,
) -> dict:
    summarizer = Summarizer(provider=provider, model=model)
    return await summarizer.summarize(title, content)


async def extract_key_points(
    title: str,
    content: str,
    provider: str | None = None,
    model: str | None = None,
) -> list[str]:
    summarizer = Summarizer(provider=provider, model=model)
    return await summarizer.extract_key_points(title, content)


async def analyze_sentiment(
    title: str,
    content: str,
    provider: str | None = None,
    model: str | None = None,
) -> str:
    summarizer = Summarizer(provider=provider, model=model)
    return await summarizer.analyze_sentiment(title, content)

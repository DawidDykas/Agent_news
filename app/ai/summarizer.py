from typing import TYPE_CHECKING
import json
import logging
import re

from bs4 import BeautifulSoup
from langchain_core.output_parsers import JsonOutputParser
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel, Field

from app.ai.prompts import (
    combine_prompt,
    key_points_prompt,
    map_reduce_prompt,
    polish_review_prompt,
    sentiment_prompt,
    summarization_prompt,
    recovery_summary_prompt,
)
from app.ai.providers import LLMProviderFactory
from app.config import get_settings

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from langchain_core.runnables import Runnable


class SummaryResult(BaseModel):
    summary: str = Field(description="Streszczenie zawierające co najmniej 4 pełne zdania")
    key_points: list[str] = Field(min_length=1, max_length=5, description="Kluczowe punkty")
    sentiment: str = Field(pattern="^(positive|negative|neutral)$", description="Sentyment")


class Summarizer:
    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        language: str | None = None,
    ) -> None:
        self.settings = get_settings()
        self.provider = provider or self.settings.ai.default_provider
        self.model = model or self.settings.ai.default_model
        self.requested_language = language
        self.llm = LLMProviderFactory.create(
            provider=self.provider,
            model=self.model,
            temperature=self.settings.ai.temperature,
            max_tokens=min(self.settings.ai.max_tokens, 2400),
        )
        if self.provider == "ollama":
            self.llm = self.llm.bind(format="json")
        self.parser = JsonOutputParser(pydantic_object=SummaryResult)
        self.chain: Runnable = summarization_prompt | self.llm | self.parser
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=3000,
            chunk_overlap=200,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    @property
    def language(self) -> str:
        return {"en": "English", "pl": "Polish", "zh": "Chinese"}.get(
            self.requested_language or self.settings.ai.summary_language,
            "English",
        )

    async def summarize(
        self,
        title: str,
        content: str,
    ) -> dict:
        title = self._clean_input(title)
        content = self._clean_input(content)
        if not title:
            raise ValueError("Cannot summarize an article without a title")
        if not content:
            content = title
        min_sentences = 4 if len(content) >= 80 else 1
        if len(content) <= 3000:
            return await self._summarize_direct(title, content, min_sentences)
        return await self._summarize_map_reduce(title, content)

    async def _summarize_direct(
        self,
        title: str,
        content: str,
        min_sentences: int = 4,
    ) -> dict:
        prompt = summarization_prompt | self.llm
        for attempt, input_content in enumerate((content, content[:1800])):
            result = await prompt.ainvoke(
                {
                    "title": title,
                    "content": input_content,
                    "language": self.language,
                },
            )
            try:
                parsed = self._parse_result(result.content, min_sentences)
                return await self._polish_result(parsed, min_sentences)
            except ValueError:
                continue
        recovery = await (recovery_summary_prompt | self.llm).ainvoke(
            {
                "title": title,
                "content": content[:1400],
                "language": self.language,
            },
        )
        try:
            parsed = self._parse_result(recovery.content, min_sentences)
            return await self._polish_result(parsed, min_sentences)
        except ValueError:
            logger.error(
                "Summary model returned no usable JSON; using extractive fallback",
            )
            return self._extractive_fallback(title, content)

    async def _summarize_map_reduce(self, title: str, content: str) -> dict:
        chunks = self.text_splitter.split_text(content)
        chunk_summaries = []

        for chunk in chunks:
            result = await (map_reduce_prompt | self.llm).ainvoke(
                {
                    "content": chunk,
                    "language": self.language,
                },
            )
            chunk_summaries.append(result.content)

        combined = "\n\n---\n\n".join(chunk_summaries)
        prompt = combine_prompt | self.llm
        for attempt, input_summaries in enumerate((combined[:12000], combined[:6000])):
            result = await prompt.ainvoke(
                {
                    "title": title,
                    "summaries": input_summaries,
                    "language": self.language,
                },
            )
            try:
                parsed = self._parse_result(result.content)
                return await self._polish_result(parsed)
            except ValueError:
                if attempt == 1:
                    raise

    def _parse_result(self, text: str, min_sentences: int = 4) -> dict:
        try:
            cleaned = self._clean_json_response(text)
            parsed = json.loads(cleaned)
            parsed = self._coerce_summary_payload(parsed)
            parsed["summary"] = self._clean_input(parsed.get("summary"))
            parsed["sentiment"] = self._normalize_sentiment(parsed.get("sentiment"))
            validated = SummaryResult.model_validate(parsed)
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            logger.warning(
                "Model returned invalid summary JSON: %s",
                text.strip()[:1000],
            )
            raise ValueError("Model returned invalid summary JSON") from exc
        if self._sentence_count(validated.summary) < min_sentences:
            raise ValueError(f"Summary must contain at least {min_sentences} sentences")
        return validated.model_dump()

    @staticmethod
    def _sentence_count(summary: str) -> int:
        return len(
            [
                sentence
                for sentence in re.split(r"(?<=[.!?])\s+", summary.strip())
                if sentence.strip()
            ],
        )

    @staticmethod
    def _clean_input(value: object) -> str:
        if not isinstance(value, str):
            return ""
        text = BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def _coerce_summary_payload(payload: object) -> dict:
        if not isinstance(payload, dict):
            raise TypeError("Summary response must be an object")

        summary = payload.get("summary")
        if isinstance(summary, dict):
            summary = summary.get("pol") or summary.get("text") or summary.get("summary")
        if isinstance(summary, list):
            summary = " ".join(str(part).strip() for part in summary if str(part).strip())

        raw_points = payload.get("key_points")
        if isinstance(raw_points, dict):
            raw_points = [raw_points]
        points: list[str] = []
        if isinstance(raw_points, list):
            for point in raw_points:
                if isinstance(point, dict):
                    point = point.get("pol") or point.get("text") or point.get("point")
                if isinstance(point, str) and point.strip():
                    points.append(point.strip())

        sentiment = payload.get("sentiment")
        if isinstance(sentiment, dict):
            sentiment = sentiment.get("subject") or sentiment.get("value")

        return {
            "summary": summary,
            "key_points": points[:5],
            "sentiment": sentiment,
        }

    async def _polish_result(self, result: dict, min_sentences: int = 4) -> dict:
        """Run a separate language-editing pass without risking a valid result."""
        try:
            response = await (polish_review_prompt | self.llm).ainvoke(
                {
                    "result": json.dumps(result, ensure_ascii=False),
                    "language": self.language,
                },
            )
            return self._parse_result(response.content, min_sentences)
        except ValueError:
            logger.warning("Polish review returned an invalid result; keeping original summary")
            return result

    @staticmethod
    def _extractive_fallback(title: str, content: str) -> dict:
        sentences = [
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", content))
            if len(sentence.strip()) > 25
        ]
        selected = sentences[:8]
        if not selected:
            selected = [title.strip() or "Brak wystarczających danych do przygotowania podsumowania."]
        summary = " ".join(selected[:6])
        key_points = selected[:5]
        return {
            "summary": summary,
            "key_points": key_points,
            "sentiment": "neutral",
        }

    @staticmethod
    def _clean_json_response(text: str) -> str:
        if not isinstance(text, str):
            raise TypeError("Summary response must be text")
        cleaned = text.strip()
        fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", cleaned, re.DOTALL | re.IGNORECASE)
        if fenced:
            cleaned = fenced.group(1).strip()
        if not cleaned.startswith("{"):
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start >= 0 and end > start:
                cleaned = cleaned[start : end + 1]
        # Small local models occasionally add a trailing comma before a closing
        # object/array even when JSON mode is enabled.
        cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
        return cleaned

    @staticmethod
    def _normalize_sentiment(value: object) -> str:
        if not isinstance(value, str):
            return "neutral"
        sentiment = value.strip().lower()
        if sentiment in {"positive", "negative", "neutral"}:
            return sentiment
        if any(marker in sentiment for marker in ("pozyt", "pozit", "posit", "dobr", "optym")):
            return "positive"
        if any(marker in sentiment for marker in ("negat", "pesym", "zł", "zle")):
            return "negative"
        if any(marker in sentiment for marker in ("neutral", "oboj", "miesz")):
            return "neutral"
        return "neutral"

    async def extract_key_points(self, title: str, content: str) -> list[str]:
        result = await (key_points_prompt | self.llm).ainvoke(
            {
                "title": title,
                "content": content[:8000],
                "language": self.language,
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
                "language": self.language,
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
    language: str | None = None,
) -> dict:
    summarizer = Summarizer(provider=provider, model=model, language=language)
    return await summarizer.summarize(title, content)


async def extract_key_points(
    title: str,
    content: str,
    provider: str | None = None,
    model: str | None = None,
    language: str | None = None,
) -> list[str]:
    summarizer = Summarizer(provider=provider, model=model, language=language)
    return await summarizer.extract_key_points(title, content)


async def analyze_sentiment(
    title: str,
    content: str,
    provider: str | None = None,
    model: str | None = None,
    language: str | None = None,
) -> str:
    summarizer = Summarizer(provider=provider, model=model, language=language)
    return await summarizer.analyze_sentiment(title, content)

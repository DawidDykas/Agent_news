"""Map-reduce article summarization with JSON validation and language review."""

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
    """Validated summary payload returned by the language model.

    :param summary: Summary text with at least four sentences.
    :param key_points: Between one and five key points.
    :param sentiment: One of ``positive``, ``negative`` or ``neutral``.
    """

    summary: str = Field(description="Summary containing at least 4 full sentences")
    key_points: list[str] = Field(min_length=1, max_length=5, description="Key points")
    sentiment: str = Field(pattern="^(positive|negative|neutral)$", description="Sentiment")


class Summarizer:
    """Generate summaries through direct, map-reduce, review and extractive paths.

    :param provider: Optional provider override.
    :param model: Optional model override.
    :param language: Optional output language override (``en``, ``pl`` or ``zh``).
    """

    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        language: str | None = None,
    ) -> None:
        """Initialize the summarizer, prompt chain and text splitter."""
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
        self.parser = JsonOutputParser(pydantic_object=SummaryResult)
        self.chain: Runnable = summarization_prompt | self.llm | self.parser
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=3000,
            chunk_overlap=200,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    @property
    def language(self) -> str:
        """Return the human-readable output language expected by the prompts.

        :returns: Language name such as ``English`` or ``Polish``.
        :rtype: str
        """
        return {"en": "English", "pl": "Polish", "zh": "Chinese"}.get(
            self.requested_language or self.settings.ai.summary_language,
            "English",
        )

    async def summarize(
        self,
        title: str,
        content: str,
    ) -> dict:
        """Summarize an article, choosing direct or map-reduce processing by length.

        :param title: Article title; required.
        :param content: Article body; the title is used when empty.
        :returns: Validated dictionary with ``summary``, ``key_points`` and ``sentiment``.
        :rtype: dict
        :raises ValueError: If the title is empty or no valid summary can be produced.
        """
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
        """Summarize a short article in one pass, retrying and falling back to extraction.

        :param title: Article title.
        :param content: Article body up to 3000 characters.
        :param min_sentences: Minimum sentence count for the result.
        :returns: Validated summary dictionary.
        :rtype: dict
        """
        prompt = summarization_prompt | self.llm
        for input_content in (content, content[:1800]):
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
            logger.warning(
                "Summary model returned no usable JSON; using extractive fallback",
            )
            return self._extractive_fallback(title, content)

    async def _summarize_map_reduce(self, title: str, content: str) -> dict:
        """Split long content into chunks, summarize each, then combine the results.

        :param title: Article title.
        :param content: Article body longer than 3000 characters.
        :returns: Validated summary dictionary.
        :rtype: dict
        :raises ValueError: If both combine attempts return invalid JSON.
        """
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
        """Parse and validate a model response.

        :param text: Raw model output.
        :param min_sentences: Minimum sentence count for the summary.
        :returns: Validated summary dictionary.
        :rtype: dict
        :raises ValueError: If the JSON is invalid or the summary is too short.
        """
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
        """Count sentences using terminal punctuation.

        :param summary: Text to inspect.
        :returns: Number of non-empty sentence fragments.
        :rtype: int
        """
        return len(
            [
                sentence
                for sentence in re.split(r"(?<=[.!?])\s+", summary.strip())
                if sentence.strip()
            ],
        )

    @staticmethod
    def _clean_input(value: object) -> str:
        """Strip HTML and collapse whitespace in an input value.

        :param value: Raw value; non-strings become an empty string.
        :returns: Normalized text.
        :rtype: str
        """
        if not isinstance(value, str):
            return ""
        text = BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def _coerce_summary_payload(payload: object) -> dict:
        """Normalize loosely shaped model payloads into the expected keys.

        :param payload: Decoded JSON value.
        :returns: Dictionary with ``summary``, ``key_points`` and ``sentiment``.
        :rtype: dict
        :raises TypeError: If the payload is not a dictionary.
        """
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
        """Polish a Polish summary with a second language-editing pass.

        The editor prompt enforces natural Polish, so it only runs for Polish
        output; applying it to another language translated the summary back to
        Polish.

        :param result: Previously validated summary payload.
        :param min_sentences: Minimum sentence count for the reviewed summary.
        :returns: Reviewed summary, or the original result when review fails.
        :rtype: dict
        """
        if self.language != "Polish":
            return result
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
        """Build a neutral summary from the first sentences of the content.

        :param title: Article title used when no sentence is usable.
        :param content: Article body.
        :returns: Dictionary with summary, key points and neutral sentiment.
        :rtype: dict
        """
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
        """Strip code fences, extract the JSON object and remove trailing commas.

        :param text: Raw model output.
        :returns: Cleaned JSON text.
        :rtype: str
        :raises TypeError: If the response is not text.
        """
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
        """Map free-form sentiment labels onto the three supported values.

        :param value: Raw sentiment value.
        :returns: ``positive``, ``negative`` or ``neutral``.
        :rtype: str
        """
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
        """Extract key points from an article using the dedicated prompt.

        :param title: Article title.
        :param content: Article body; truncated to 8000 characters.
        :returns: Key points parsed from the model response; empty on invalid JSON.
        :rtype: list[str]
        """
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
        """Classify article sentiment using the dedicated prompt.

        :param title: Article title.
        :param content: Article body; truncated to 8000 characters.
        :returns: ``positive``, ``negative`` or ``neutral``.
        :rtype: str
        """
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
    """Summarize an article using a short-lived summarizer instance.

    :param title: Article title.
    :param content: Article body.
    :param provider: Optional provider override.
    :param model: Optional model override.
    :param language: Optional output language override.
    :returns: Validated summary dictionary.
    :rtype: dict
    """
    summarizer = Summarizer(provider=provider, model=model, language=language)
    return await summarizer.summarize(title, content)


async def extract_key_points(
    title: str,
    content: str,
    provider: str | None = None,
    model: str | None = None,
    language: str | None = None,
) -> list[str]:
    """Extract key points using a short-lived summarizer instance.

    :param title: Article title.
    :param content: Article body.
    :param provider: Optional provider override.
    :param model: Optional model override.
    :param language: Optional output language override.
    :returns: Key points parsed from the model response.
    :rtype: list[str]
    """
    summarizer = Summarizer(provider=provider, model=model, language=language)
    return await summarizer.extract_key_points(title, content)


async def analyze_sentiment(
    title: str,
    content: str,
    provider: str | None = None,
    model: str | None = None,
    language: str | None = None,
) -> str:
    """Classify sentiment using a short-lived summarizer instance.

    :param title: Article title.
    :param content: Article body.
    :param provider: Optional provider override.
    :param model: Optional model override.
    :param language: Optional output language override.
    :returns: ``positive``, ``negative`` or ``neutral``.
    :rtype: str
    """
    summarizer = Summarizer(provider=provider, model=model, language=language)
    return await summarizer.analyze_sentiment(title, content)

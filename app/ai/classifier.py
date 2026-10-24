from typing import Optional
from uuid import UUID

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.runnables import Runnable
from pydantic import BaseModel, Field

from app.ai.providers import LLMProviderFactory
from app.ai.prompts import classification_prompt
from app.config import get_settings


class CategoryClassification(BaseModel):
    name: str = Field(description="Nazwa kategorii")
    confidence: float = Field(ge=0.0, le=1.0, description="Pewność klasyfikacji 0-1")


class ClassificationResult(BaseModel):
    categories: list[CategoryClassification] = Field(min_length=1)


class Classifier:
    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.settings = get_settings()
        self.provider = provider or self.settings.ai.default_provider
        self.model = model or self.settings.ai.default_model
        self.llm = LLMProviderFactory.create(
            provider=self.provider,
            model=self.model,
            temperature=self.settings.ai.temperature,
            max_tokens=self.settings.ai.max_tokens,
        )
        self.parser = JsonOutputParser(pydantic_object=ClassificationResult)
        self.chain: Runnable = classification_prompt | self.llm | self.parser

    def _get_category_list(self, categories: list[dict]) -> str:
        lines = []
        for cat in categories:
            keywords = ", ".join(cat.get("keywords", [])) if cat.get("keywords") else "brak"
            lines.append(
                f"- {cat['name']}: {cat.get('description', '')} (słowa kluczowe: {keywords})"
            )
        return "\n".join(lines)

    async def classify(
        self,
        title: str,
        content: str,
        categories: list[dict],
    ) -> list[dict]:
        category_list = self._get_category_list(categories)

        result = await self.chain.ainvoke(
            {
                "title": title,
                "content": content[:8000],  # Limit content length
                "categories": category_list,
            }
        )

        return [
            {"name": c["name"], "confidence": c["confidence"]} for c in result.get("categories", [])
        ]


async def classify_article(
    title: str,
    content: str,
    categories: list[dict],
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> list[dict]:
    classifier = Classifier(provider=provider, model=model)
    return await classifier.classify(title, content, categories)

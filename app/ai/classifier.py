from typing import TYPE_CHECKING
import logging

from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field

from app.ai.prompts import classification_prompt
from app.ai.providers import LLMProviderFactory
from app.config import get_settings

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from langchain_core.runnables import Runnable


class CategoryClassification(BaseModel):
    name: str = Field(description="Nazwa kategorii")
    confidence: float = Field(ge=0.0, le=1.0, description="Pewność klasyfikacji 0-1")


class ClassificationResult(BaseModel):
    categories: list[CategoryClassification] = Field(max_length=5)


class Classifier:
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
        self.parser = JsonOutputParser(pydantic_object=ClassificationResult)
        self.chain: Runnable = classification_prompt | self.llm | self.parser

    def _get_category_list(self, categories: list[dict]) -> str:
        lines = []
        for cat in categories:
            keywords = ", ".join(cat.get("keywords", [])) if cat.get("keywords") else "brak"
            lines.append(
                f"- {cat['name']}: {cat.get('description', '')} (słowa kluczowe: {keywords})",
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
            },
        )

        categories_result = result if isinstance(result, list) else result.get("categories", [])
        validated = ClassificationResult.model_validate({"categories": categories_result})
        available_names = {category["name"]: category["name"] for category in categories}
        normalized_names = {name.casefold(): name for name in available_names}
        unknown_names = set()
        known_categories = []
        for category in validated.categories:
            canonical_name = normalized_names.get(category.name.strip().casefold())
            if canonical_name is None:
                unknown_names.add(category.name)
                continue
            known_categories.append(
                category.model_copy(update={"name": canonical_name}),
            )
        if unknown_names:
            logger.warning(
                "Model returned unknown categories; ignoring them: %s",
                sorted(unknown_names),
            )
        return [
            category.model_dump() for category in known_categories
        ]


async def classify_article(
    title: str,
    content: str,
    categories: list[dict],
    provider: str | None = None,
    model: str | None = None,
) -> list[dict]:
    classifier = Classifier(provider=provider, model=model)
    return await classifier.classify(title, content, categories)

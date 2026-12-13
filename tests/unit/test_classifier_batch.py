"""Unit tests for batched title classification parsing."""

import asyncio

from app.ai.classifier import Classifier

CATEGORIES = [
    {"name": "Technology", "description": "Tech", "keywords": ["software"]},
    {"name": "Business", "description": "Business", "keywords": ["market"]},
]


class FakeBatchChain:
    def __init__(self, response: dict) -> None:
        self.response = response
        self.payload = None

    async def ainvoke(self, payload: dict) -> dict:
        self.payload = payload
        return self.response


def test_batch_classification_normalizes_names_and_indexes() -> None:
    classifier = object.__new__(Classifier)
    classifier.batch_chain = FakeBatchChain({
        "items": [
            {"index": 1, "categories": [{"name": "technology", "confidence": 0.9}]},
            {"index": 2, "categories": [{"name": "Unknown", "confidence": 0.8}]},
            {"index": 9, "categories": [{"name": "Business", "confidence": 0.7}]},
        ],
    })

    result = asyncio.run(classifier.classify_batch(["First", "Second"], CATEGORIES))

    assert result == {1: [{"name": "Technology", "confidence": 0.9}], 2: []}
    assert "1. First" in classifier.batch_chain.payload["titles"]
    assert "2. Second" in classifier.batch_chain.payload["titles"]


def test_batch_classification_empty_titles_skips_model() -> None:
    classifier = object.__new__(Classifier)
    classifier.batch_chain = FakeBatchChain({"items": []})

    assert asyncio.run(classifier.classify_batch([], CATEGORIES)) == {}
    assert classifier.batch_chain.payload is None

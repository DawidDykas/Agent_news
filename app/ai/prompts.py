from langchain_core.prompts import ChatPromptTemplate

CLASSIFICATION_SYSTEM = """Jesteś ekspertem do kategoryzacji artykułów newsowych.
Przypisz artykuł do jednej lub więcej kategorii z podanej listy.
Zwróć wynik jako JSON z polami: categories (lista obiektów z name, confidence)."""

CLASSIFICATION_USER = """Artykuł:
Tytuł: {title}
Treść: {content}

Dostępne kategorie:
{categories}

Przykłady:
1. "Nowy iPhone 15 zaprezentowany" -> [{{"name": "Technologia", "confidence": 0.95}}]
2. "Wybory prezydenckie w USA" -> [{{"name": "Polityka", "confidence": 0.9}}, {{"name": "Świat", "confidence": 0.8}}]
3. "Nowe leki na raka" -> [{{"name": "Zdrowie", "confidence": 0.9}}, {{"name": "Nauka", "confidence": 0.7}}]

Zwróć TYLKO poprawny JSON."""


classification_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", CLASSIFICATION_SYSTEM),
        ("user", CLASSIFICATION_USER),
    ],
)


SUMMARIZATION_SYSTEM = """Jesteś ekspertem do streszczania artykułów newsowych.
Stwórz zwięzłe streszczenie (2-3 akapity), wyciągnij kluczowe punkty (3-5 punktów) i określ sentyment.
Zwróć wynik jako JSON z polami: summary, key_points, sentiment."""

SUMMARIZATION_USER = """Artykuł:
Tytuł: {title}
Treść: {content}

Stwórz:
1. Streszczenie (2-3 akapity po polsku)
2. Kluczowe punkty (3-5 bullet points po polsku)
3. Sentyment: "positive" | "negative" | "neutral"

Zwróć TYLKO poprawny JSON w formacie:
{{
  "summary": "...",
  "key_points": ["...", "..."],
  "sentiment": "positive|negative|neutral"
}}"""


summarization_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", SUMMARIZATION_SYSTEM),
        ("user", SUMMARIZATION_USER),
    ],
)


MAP_REDUCE_SUMMARY_SYSTEM = """Stwórz streszczenie fragmentu artykułu. Skup się na kluczowych faktach.
Zwróć zwięzłe streszczenie (1-2 akapity)."""

MAP_REDUCE_SUMMARY_USER = """Fragment artykułu:
{content}

Streszczenie:"""

map_reduce_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", MAP_REDUCE_SUMMARY_SYSTEM),
        ("user", MAP_REDUCE_SUMMARY_USER),
    ],
)


COMBINE_SUMMARY_SYSTEM = """Połącz poniższe streszczenia fragmentów w spójne całe.
Stwórz kompletne streszczenie (2-3 akapity), kluczowe punkty (3-5) i sentyment.
Zwróć JSON: {{summary, key_points, sentiment}}."""

COMBINE_SUMMARY_USER = """Streszczenia fragmentów:
{summaries}

Oryginalny tytuł: {title}

Pełne streszczenie (JSON):"""

combine_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", COMBINE_SUMMARY_SYSTEM),
        ("user", COMBINE_SUMMARY_USER),
    ],
)


KEY_POINTS_SYSTEM = """Wyciągnij 3-5 najważniejszych punktów z artykułu.
Każdy punkt ma być jednym zdaniem. Zwróć listę stringów JSON."""

KEY_POINTS_USER = """Artykuł:
Tytuł: {title}
Treść: {content}

Kluczowe punkty (JSON array):"""

key_points_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", KEY_POINTS_SYSTEM),
        ("user", KEY_POINTS_USER),
    ],
)


SENTIMENT_SYSTEM = """Określ sentyment artykułu: "positive" | "negative" | "neutral".
Zwróć TYLKO jedną wartość: positive/negative/neutral."""

SENTIMENT_USER = """Artykuł:
Tytuł: {title}
Treść: {content}

Sentyment:"""

sentiment_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", SENTIMENT_SYSTEM),
        ("user", SENTIMENT_USER),
    ],
)

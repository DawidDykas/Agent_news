"""Prompt templates used by the classification and summarization chains."""

from langchain_core.prompts import ChatPromptTemplate

CLASSIFICATION_SYSTEM = """You are an expert at categorizing news articles.
Przypisz artykuł do jednej lub więcej kategorii z podanej listy.
Używaj wyłącznie nazw kategorii występujących na liście. Nie twórz nowych kategorii,
nie zmieniaj nazw kategorii i nie zwracaj tematów takich jak "Climate Change" lub "Disruption",
jeśli nie ma ich na liście.
Zwróć wynik jako JSON z polami: categories (lista obiektów z name, confidence)."""

CLASSIFICATION_USER = """Artykuł:
Tytuł: {title}
Treść: {content}

Dostępne kategorie:
{categories}

Przykłady:
1. "Nowy iPhone 15 zaprezentowany" -> [{{"name": "Technology", "confidence": 0.95}}]
2. "Wybory prezydenckie w USA" -> [{{"name": "Politics", "confidence": 0.9}}, {{"name": "World", "confidence": 0.8}}]
3. "Nowe leki na raka" -> [{{"name": "Health", "confidence": 0.9}}, {{"name": "Science", "confidence": 0.7}}]

Zwróć TYLKO poprawny JSON."""


classification_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", CLASSIFICATION_SYSTEM),
        ("user", CLASSIFICATION_USER),
    ],
)

BATCH_CLASSIFICATION_SYSTEM = """You are an expert at categorizing news articles by title.
Assign every numbered title to one or more categories from the provided list.
Use only category names from the list; never invent categories or topics.
Return JSON with one item per input index, in the same order:
{{"items":[{{"index":1,"categories":[{{"name":"Technology","confidence":0.95}}]}}]}}
Use an empty categories list when no category fits. Include every index exactly once."""

BATCH_CLASSIFICATION_USER = """Titles:
{titles}

Available categories:
{categories}

Return ONLY valid JSON."""

batch_classification_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", BATCH_CLASSIFICATION_SYSTEM),
        ("user", BATCH_CLASSIFICATION_USER),
    ],
)


SUMMARIZATION_SYSTEM = """You are an expert at creating accurate, comprehensive news summaries.
The entire response, including summary and every key_points item, MUST be written in {language}.
Do not use another language except for proper names, quotations, and terms that cannot be translated.
Write like an experienced news editor: simple, natural sentences without machine-translated phrasing.
Write a comprehensive, coherent summary of at least 4 full sentences in 3-5 paragraphs. Start with the most important information,
without phrases such as "in this article", "the article presents" or "the author describes".
Include the most important facts, people and institutions, dates, numbers, causes and effects, and never invent details.
Do not repeat sentences. Extract 3-5 concrete key points and determine the sentiment.
Return the result as JSON with fields: summary, key_points, sentiment."""

SUMMARIZATION_USER = """Article:
Title: {title}
Content: {content}

Create:
1. A comprehensive summary (at least 4 full sentences in 3-5 paragraphs in the requested language, preserving facts and avoiding meta-commentary)
2. Key points (3-5 complete, grammatically correct sentences in the requested language)
3. Sentiment: return exactly one of "positive", "negative", or "neutral"

Return ONLY valid JSON in this format:
{{
  "summary": "...",
  "key_points": ["...", "..."],
  "sentiment": "positive|negative|neutral"
}}"""

POLISH_REVIEW_SYSTEM = """You are a language editor. Edit the summary so it,
aby brzmiało jak naturalny tekst napisany przez polskiego dziennikarza.
The requested output language is {language}. Write all ordinary text exclusively in that language.
Zachowaj wszystkie fakty, liczby, daty, osoby i ostrożne sformułowania z materiału.
Nie dodawaj informacji i nie zmieniaj znaczenia. Popraw gramatykę, składnię, odmianę,
interpunkcję, szyk zdań, kalki językowe i powtórzenia. Usuń urwane lub nienaturalne zdania.
Write only in the requested language, except for proper names and necessary terms.
Nie używaj zwrotów „w tym artykule”, „artykuł przedstawia” ani „autor opisuje”.
Zachowaj co najmniej 4 pełne zdania w summary, 3-5 akapitów oraz 3-5 pełnych zdań w key_points.
Zwróć wyłącznie poprawny JSON z polami summary, key_points i sentiment."""

POLISH_REVIEW_USER = """Edit the following result in {language}. Translate ordinary text into the requested language,
zwykłego tekstu na naturalną polszczyznę; pozostaw bez zmian wyłącznie nazwy własne,
skróty i terminy, dla których nie ma dobrego polskiego odpowiednika.
Nie dodawaj pól pol, english, text, lang ani żadnych innych pól.

Zredaguj poniższy wynik:
{result}

Zwróć wyłącznie ten format:
{{"summary":"3-5 akapitów","key_points":["pełne zdanie","pełne zdanie","pełne zdanie"],"sentiment":"positive|negative|neutral"}}"""

polish_review_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", POLISH_REVIEW_SYSTEM),
        ("user", POLISH_REVIEW_USER),
    ],
)


summarization_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", SUMMARIZATION_SYSTEM),
        ("user", SUMMARIZATION_USER),
    ],
)

RECOVERY_SUMMARY_SYSTEM = """Return only a valid JSON object in the requested language.
Wymagane są wszystkie pola: summary (co najmniej 4 pełne zdania), key_points (3 krótkie pełne zdania)
oraz sentiment (dokładnie positive, negative albo neutral).
Nie zwracaj pustego obiektu i nie pomijaj żadnego pola."""

RECOVERY_SUMMARY_USER = """Tytuł: {title}
Treść:
{content}

JSON:"""

recovery_summary_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", RECOVERY_SUMMARY_SYSTEM),
        ("user", RECOVERY_SUMMARY_USER),
    ],
)


MAP_REDUCE_SUMMARY_SYSTEM = """Create a detailed summary of the article fragment in {language}.
The entire response must be in that language, except for proper names and necessary terms.
Zachowaj fakty, daty, liczby i zależności przyczynowo-skutkowe. Zwróć 2-3 pełne akapity bez dopowiadania."""

MAP_REDUCE_SUMMARY_USER = """Fragment artykułu:
{content}

Streszczenie:"""

map_reduce_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", MAP_REDUCE_SUMMARY_SYSTEM),
        ("user", MAP_REDUCE_SUMMARY_USER),
    ],
)


COMBINE_SUMMARY_SYSTEM = """Combine the following fragment summaries into a coherent summary in {language}.
The entire response, including summary and key_points, MUST be in that language.
Zadbaj o poprawność gramatyczną, składniową, ortograficzną i interpunkcyjną.
Używaj naturalnego polskiego języka, pełnych zdań i poprawnej odmiany wyrazów.
Elementy oznaczone preferencją użytkownika są najważniejsze: przedstaw je jako pierwsze
i poświęć im najwięcej miejsca. Dopiero potem opisz pozostałe istotne informacje.
Zacznij od najważniejszej informacji. Nie używaj zwrotów „w tym artykule”, „artykuł przedstawia”,
„autor opisuje” ani innych metakomentarzy.
Stwórz obszerne kompletne streszczenie (co najmniej 4 pełne zdania w 3-5 akapitach), kluczowe punkty (3-5) i sentyment.
W polu sentiment zwróć dokładnie jedną wartość: positive, negative albo neutral.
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


KEY_POINTS_SYSTEM = """Extract 3-5 most important points from the article in {language}.
Each point must be in that language, except for proper names and necessary terms.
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


SENTIMENT_SYSTEM = """Determine the article sentiment: "positive" | "negative" | "neutral".
Respond according to the requested language: {language}.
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

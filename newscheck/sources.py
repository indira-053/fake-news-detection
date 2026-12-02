"""Retrieve dated, attributed source notes for a single claim."""

import json
import re
from functools import lru_cache
from itertools import chain
from pathlib import Path

from newscheck.evidence import canonical, informative_terms
from newscheck.passage_ranker import rank_passages

SOURCE_PATH = Path(__file__).resolve().parents[1] / "data" / "source_articles.json"
SENTENCE_BREAK = re.compile(
    r"\n+|(?<=[!?])\s+|(?<=\.)(?<!\b[A-Z]\.)(?<!\bMr\.)(?<!\bMs\.)"
    r"(?<!\bDr\.)(?<!\bMrs\.)(?<!\bProf\.)\s+"
)


@lru_cache(maxsize=1)
def source_articles():
    return json.loads(SOURCE_PATH.read_text(encoding="utf-8"))["articles"]


def article_sentences(article):
    parts = SENTENCE_BREAK.split(article.strip())
    return list(dict.fromkeys(
        part.strip() for part in parts
        if 4 <= len(part.split()) and len(part.strip()) <= 1500
    ))


def find_source_notes(claim, limit=3):
    """Rank eligible notes, returning at most one passage per source document."""
    query_terms = informative_terms(claim)
    # A year or a unit by itself does little to identify the subject of a claim.
    query_words = {term for term in query_terms if any(c.isalpha() for c in term)}
    if len(query_words) < 2 or limit <= 0:
        return []

    exact = []
    candidates = []
    query = canonical(claim)
    for article in source_articles():
        for passage in article["passages"]:
            if query == canonical(passage):
                exact.append((article, passage, True))
                continue
            shared = query_words & informative_terms(passage)
            if len(shared) >= 2 and len(shared) / len(query_words) >= 0.25:
                candidates.append((article, passage, False))

    order = rank_passages(claim, [row[1] for row in candidates]) if candidates else []
    matches = []
    used = set()
    for article, passage, same in chain(exact, (candidates[i] for i in order)):
        if article["id"] in used:
            continue
        used.add(article["id"])
        excerpt = article.get("excerpt", {})
        index = excerpt.get("passage_index")
        quote = ""
        if isinstance(index, int) and 0 <= index < len(article["passages"]):
            if article["passages"][index] == passage:
                quote = excerpt.get("text", "")
        matches.append({"article": article, "passage": passage, "exact": same, "quote": quote})
        if len(matches) >= limit:
            break
    return matches

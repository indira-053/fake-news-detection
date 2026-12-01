"""Retrieve previously reviewed wording from the bundled AVeriTeC records."""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

INDEX_PATH = Path(__file__).resolve().parents[1] / "artifacts/claim_reviews.json"


def canonical(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def informative_terms(text):
    return set(re.findall(r"\b\w+\b", canonical(text))) - ENGLISH_STOP_WORDS


@lru_cache(maxsize=1)
def review_index():
    data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    records = data["records"]
    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2), sublinear_tf=True, strip_accents="unicode"
    )
    matrix = vectorizer.fit_transform([record["claim"] for record in records])
    terms = [informative_terms(record["claim"]) for record in records]
    return records, vectorizer, matrix, terms


def search_reviews(claim: str, limit: int = 3) -> list[dict]:
    """Return candidate records. Each annotation belongs only to its displayed original claim."""
    if not claim.strip() or limit <= 0:
        return []
    query = canonical(claim)
    records, vectorizer, matrix, terms = review_index()
    vector = vectorizer.transform([query])
    if not vector.nnz:
        return []
    scores = (matrix @ vector.T).toarray().ravel()
    query_terms = informative_terms(query)
    matches = []
    for index in np.argsort(-scores, kind="stable"):
        record = records[index]
        same = canonical(record["claim"]) == query
        if not same and scores[index] < 0.25:
            break
        # Two shared content words reduce generic or person-name-only hits.
        # A score ranks candidate text; it never assigns a rating to the input.
        if not same and len(query_terms & terms[index]) < 2:
            continue
        matches.append(
            {**record, "match": "same wording" if same else "related wording"}
        )
        if len(matches) >= limit:
            break
    return matches

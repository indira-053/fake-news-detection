"""Rank short candidate passages for relevance to one claim."""

from collections import Counter
from functools import lru_cache
import json
from math import log, sqrt
from pathlib import Path
import re
import unicodedata

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS


MODEL_PATH = Path(__file__).resolve().parents[1] / "artifacts" / "passage_ranker.json"
FEATURES = (
    "tfidf_cosine", "distinct_claim_terms_covered", "distinct_passage_terms_covered",
    "idf_claim_terms_covered", "idf_passage_terms_covered", "adjacent_term_dice",
    "character_trigram_dice", "digit_terms_covered", "capitalized_terms_covered",
)
TOKEN = re.compile(r"[^\W_]+(?:[.,]\d+)?", re.UNICODE)
STOP = ENGLISH_STOP_WORDS - {"no", "not", "never", "without", "against", "less", "more"}


def _terms(text):
    raw = TOKEN.findall(unicodedata.normalize("NFKC", text))
    selected = [word for word in raw if word.casefold() not in STOP]
    words = [word.casefold() for word in selected]
    capitals = {word.casefold() for word in selected if word[:1].isupper()}
    return words, capitals


def _dice(first, second):
    return 2 * len(first & second) / max(1, len(first) + len(second))


def _trigrams(words):
    return {word[i:i + 3] for word in words for i in range(len(word) - 2)}


def passage_features(claim, passages):
    """Compute lexical features without using source IDs, verdicts or sentence position."""
    words, capitals = _terms(claim)
    query = Counter(words)
    query_set = set(query)
    query_pairs = set(zip(words, words[1:]))
    query_chars = _trigrams(query_set)
    digits = {word for word in query_set if any(char.isdigit() for char in word)}
    candidates = [_terms(passage)[0] for passage in passages]
    document_frequency = Counter(word for tokens in candidates for word in set(tokens))
    idf = {word: 1 + log((1 + len(candidates)) / (1 + document_frequency[word]))
           for word in query_set | document_frequency.keys()}
    query_weights = {word: (1 + log(count)) * idf[word] for word, count in query.items()}
    query_norm = sqrt(sum(weight ** 2 for weight in query_weights.values()))
    query_idf = sum(idf[word] for word in sorted(query_set))
    matrix = []
    for tokens in candidates:
        counts = Counter(tokens)
        common = query_set.intersection(counts)
        weights = {word: (1 + log(count)) * idf[word] for word, count in counts.items()}
        passage_norm = sqrt(sum(weight ** 2 for weight in weights.values()))
        dot = sum(query_weights[word] * weights[word] for word in sorted(common))
        common_idf = sum(idf[word] for word in sorted(common))
        matrix.append([
            dot / max(1, query_norm * passage_norm),
            len(common) / max(1, len(query_set)),
            len(common) / max(1, len(counts)),
            common_idf / max(1, query_idf),
            common_idf / max(1, sum(idf[word] for word in counts)),
            _dice(query_pairs, set(zip(tokens, tokens[1:]))),
            _dice(query_chars, _trigrams(counts)),
            len(digits.intersection(counts)) / max(1, len(digits)),
            len(capitals.intersection(counts)) / max(1, len(capitals)),
        ])
    return np.asarray(matrix, dtype=float).reshape(-1, len(FEATURES))


@lru_cache(maxsize=1)
def _weights():
    if not MODEL_PATH.is_file():
        return np.asarray([1.0] + [0.0] * (len(FEATURES) - 1))
    model = json.loads(MODEL_PATH.read_text(encoding="utf-8"))
    weights = np.asarray(model["weights"], dtype=float)
    if (model.get("version") != 1 or tuple(model["features"]) != FEATURES
            or weights.shape != (len(FEATURES),) or not np.isfinite(weights).all()):
        raise ValueError("The evidence passage model has an incompatible format.")
    return weights


def ranked_indices(features, weights):
    scores = features @ weights
    scores[~features.any(axis=1)] = -np.inf
    return np.argsort(-scores, kind="stable").tolist()


def rank_passages(claim, passages):
    """Return original indices, best first. A high rank is neither support nor refutation."""
    if not passages or not claim.strip():
        return list(range(len(passages)))
    return ranked_indices(passage_features(claim, passages), _weights())

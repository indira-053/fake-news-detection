"""Search brief source excerpts sampled from the AVeriTeC training candidate documents."""

import json
from functools import lru_cache
from pathlib import Path

from newscheck.evidence import informative_terms
from newscheck.passage_ranker import rank_passages

CANDIDATE_PATH = Path(__file__).resolve().parents[1] / "data" / "candidate_documents.json"


@lru_cache(maxsize=1)
def candidate_documents():
    return json.loads(CANDIDATE_PATH.read_text(encoding="utf-8"))["documents"]


def find_candidates(claim, limit=3):
    """Return relevant reading leads from a pooled index, without using any claim labels."""
    terms = {word for word in informative_terms(claim) if any(ch.isalpha() for ch in word)}
    if limit <= 0 or len(terms) < 2:
        return []

    documents = []
    texts = []
    for document in candidate_documents():
        searchable = f"{document['title']}. {document['passage']}"
        shared = terms & informative_terms(searchable)
        if len(shared) >= 2 and len(shared) / len(terms) >= 0.25:
            documents.append(document)
            texts.append(searchable)
    order = rank_passages(claim, texts)
    return [documents[index] for index in order[:limit]]

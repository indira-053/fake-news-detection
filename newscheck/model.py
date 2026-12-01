"""Local article-style screening. Labels describe resemblance to training examples."""

from functools import lru_cache
from html import unescape
from pathlib import Path
import re

import joblib
import numpy as np


ARTIFACT_PATH = Path(__file__).resolve().parents[1] / "artifacts" / "pipeline.joblib"
MIN_WORDS = 20
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)
DATELINE = re.compile(r"^\s*[^()\n]{0,110}\(\s*(?:reuters|ap|afp)\s*\)\s*[-–—:]?\s*", re.I)
AGENCY = re.compile(r"\b(?:reuters|thomson reuters)\b", re.I)
FOOTER = re.compile(
    r"\b(?:featured (?:image|photo)(?:\s+(?:credit|via|by|courtesy|from))?"
    r"|(?:photo|image)\s+(?:credit\s*:|by|via)|reporting by|editing by)\b.{0,350}$",
    re.I | re.S,
)
LINK = re.compile(r"https?://\S+|www\.\S+|pic\.twitter\.com/\S+", re.I)
MARKUP = re.compile(r"<[^<>\n]{1,150}>")


def normalize_text(text):
    """Identical normalization for training and serving. Keep numbers and negation."""
    value = DATELINE.sub("", unescape(text or "").strip())
    value = FOOTER.sub(" ", value)
    value = LINK.sub(" ", value)
    value = MARKUP.sub(" ", value)
    value = AGENCY.sub(" ", value)
    return " ".join(value.lower().split())


@lru_cache(maxsize=1)
def load_bundle():
    return joblib.load(ARTIFACT_PATH)


def check_input(cleaned, vocabulary):
    words = WORD.findall(cleaned)
    word_count = len(words)
    if word_count < MIN_WORDS:
        return word_count, "short"
    if sum(word.isascii() for word in words) < word_count * 0.65:
        return word_count, "language"
    distinct_words = {word for word in words if len(word) > 1}
    known = sum(word in vocabulary for word in distinct_words)
    if known < 8 or known < 0.25 * len(distinct_words):
        return word_count, "vocabulary"
    return word_count, None


UNCERTAIN_REASONS = {
    "short": "Please supply at least 20 words of article text.",
    "language": "The model was trained on English articles and has too little usable English text.",
    "vocabulary": "Too few distinct words match the model's English training vocabulary.",
    "low_margin": "The model's score fell below the decision threshold set on the validation articles.",
}


def classify_many(texts, *, bundle=None):
    texts = list(texts)
    if not texts:
        return []
    if bundle is None:
        bundle = load_bundle()
    pipeline = bundle["pipeline"]
    tfidf = pipeline.named_steps["tfidf"]
    classifier = pipeline.named_steps["classifier"]
    feature_names = tfidf.get_feature_names_out()
    cleaned = [normalize_text(text) for text in texts]
    matrix = tfidf.transform(cleaned)
    probabilities = classifier.predict_proba(matrix)
    responses = []
    for index, article in enumerate(cleaned):
        predicted_real = probabilities[index, 1] > 0.5
        forced_label = "Likely real" if predicted_real else "Likely fake"
        confidence = float(probabilities[index].max())
        word_count, issue = check_input(article, tfidf.vocabulary_)
        if not issue and confidence < bundle["threshold"]:
            issue = "low_margin"
        features = []
        if issue is None:
            row = matrix.getrow(index)
            direction = 1 if predicted_real else -1
            weights = direction * classifier.coef_[0, row.indices] * row.data
            ordered = np.argsort(-weights, kind="stable")
            features = [str(feature_names[row.indices[i]]) for i in ordered[:4] if weights[i] > 0]
        label = "Uncertain" if issue else forced_label
        explanation = UNCERTAIN_REASONS.get(issue)
        if not explanation:
            group = "real" if predicted_real else "fake"
            explanation = f"The wording resembles articles labelled {group} in the training collection."
        responses.append({
            "label": label,
            "forced_label": forced_label,
            "model_score": confidence if issue in (None, "low_margin") else None,
            "reason": issue or "classified",
            "word_count": word_count,
            "features": features,
            "explanation": explanation,
        })
    return responses


def classify(text):
    return classify_many([text])[0]

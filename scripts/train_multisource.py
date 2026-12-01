"""Fit a development candidate using only ISOT and Michigan FakeNewsAMT.

Writes to a separate directory. Celebrity and BuzzFeed-Webis are evaluated after
the model and abstention threshold have been fixed using training/validation data.
"""

import argparse
from collections import defaultdict
from functools import partial
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

import joblib
import numpy as np
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import Pipeline

import evaluate_external as external
from train import ROOT, SEED, eligibility, evaluate, load_corpus, make_split
from newscheck.model import classify_many, normalize_text


def read_michigan(path, subset):
    rows = []
    with ZipFile(path) as archive:
        for member in sorted(archive.namelist()):
            parts = Path(member).parts
            if len(parts) != 4 or parts[1] != subset or not member.endswith(".txt"):
                continue
            doc_id = Path(member).stem
            pairing = re.search(r"^([a-z]*)(\d+)", doc_id)
            if not pairing:
                raise ValueError(f"Unexpected article ID: {doc_id}")
            text = archive.read(member).decode("utf-8-sig").strip()
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            has_title = len(lines) >= 2 and len(lines[0].split()) <= 45
            title = lines[0] if lines and has_title else ""
            body = " ".join(lines[1:] if has_title else lines)
            rows.append({
                "id": doc_id, "group": pairing[0], "topic": pairing[1], "title": title,
                "text": body, "label": int(parts[2] == "legit"),
                "rating": "mostly true" if parts[2] == "legit" else "mostly false",
                "publisher": subset, "url": "",
            })
    return rows


def split_amt(rows, excluded_bodies, excluded_titles):
    excluded_pairs = {row["group"] for row in rows if external.fingerprint(row["text"]) in excluded_bodies
                      or (len(row["title"].split()) >= 8 and external.fingerprint(row["title"]) in excluded_titles)}
    # Exclude both pairs if a reprint would connect different original stories.
    by_body = defaultdict(set)
    for row in rows:
        by_body[external.fingerprint(row["text"])].add(row["group"])
    for groups in by_body.values():
        if len(groups) > 1:
            excluded_pairs.update(groups)
    remaining = [row for row in rows if row["group"] not in excluded_pairs]
    grouped = defaultdict(set)
    for row in remaining:
        grouped[row["topic"]].add(row["group"])
    rng = np.random.default_rng(SEED)
    valid_pairs = set()
    for pairs in grouped.values():
        ordered = np.array(sorted(pairs))
        valid_pairs.update(rng.permutation(ordered)[:max(1, round(len(ordered) / 5))])
    return ([row for row in remaining if row["group"] not in valid_pairs],
            [row for row in remaining if row["group"] in valid_pairs], sorted(excluded_pairs))


def build_candidate(train_sets, validation_sets):
    (isot_x, isot_y), (amt_x, amt_y) = train_sets
    # The vocabulary must occur in both collections; suppress names and phrases unique to one source.
    shared = CountVectorizer(ngram_range=(1, 2), min_df=3, binary=True).fit(amt_x)
    counts = np.asarray(shared.transform(isot_x).sum(axis=0)).ravel()
    terms = shared.get_feature_names_out()[counts >= 20]
    tfidf = TfidfVectorizer(ngram_range=(1, 2), vocabulary=terms.tolist(), sublinear_tf=True)
    # Learn IDF on a training-only, size-matched sample so the larger corpus cannot dominate IDF.
    rng = np.random.default_rng(SEED)
    sampled = np.concatenate([rng.choice(np.flatnonzero(isot_y == c), (amt_y == c).sum(), replace=False)
                              for c in (0, 1)])
    tfidf.fit(np.concatenate([isot_x[sampled], amt_x]))
    train_matrix = tfidf.transform(np.concatenate([isot_x, amt_x]))
    weights = []
    for _, labels in train_sets:
        class_sizes = np.bincount(labels)
        weights.extend(len(amt_y) / (2 * class_sizes[labels]))
    val_matrices = [tfidf.transform(texts) for texts, _ in validation_sets]
    eligible = [eligibility(texts, tfidf.vocabulary_) for texts, _ in validation_sets]
    chosen = None
    for c in (1.0, 4.0, 16.0):
        lr = LogisticRegression(C=c, solver="liblinear", max_iter=300, random_state=SEED)
        lr.fit(train_matrix, np.concatenate([isot_y, amt_y]), sample_weight=weights)
        scores = [f1_score(labels, lr.predict(m), average="macro")
                  for (_, labels), m in zip(validation_sets, val_matrices)]
        average = float(np.mean(scores))
        if chosen is None or average > chosen[0]:
            chosen = (average, lr)
    lr = chosen[1]
    val_probas = [lr.predict_proba(m) for m in val_matrices]
    best_utility = -float("inf")
    threshold = 0.5
    for t in np.arange(50, 100) / 100:
        utilities = []
        for (_, labels), probabilities, usable in zip(validation_sets, val_probas, eligible):
            keep = usable & (probabilities.max(axis=1) >= t)
            if keep.mean() < 0.25:
                break
            gain = np.where(probabilities.argmax(axis=1) == labels, 1.0, -2.0)
            utilities.append(float((gain * keep).mean()))
        if len(utilities) == 2 and np.mean(utilities) > best_utility:
            best_utility = float(np.mean(utilities))
            threshold = float(t)
    if not np.isfinite(best_utility):
        raise ValueError("No validation threshold satisfies minimum coverage for both corpora.")
    return {"pipeline": Pipeline([("tfidf", tfidf), ("classifier", lr)]), "threshold": threshold}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data/raw")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    data, dest = args.data_dir, args.output_dir
    if dest.resolve() == (ROOT / "artifacts").resolve():
        parser.error("Choose a development directory for this evaluation run.")
    dest.mkdir(parents=True, exist_ok=True)
    michigan = data / "michigan/fakeNewsDatasets.zip"
    bodies, groups, labels, counts, checksums = load_corpus(data)
    train, validation, test = make_split(labels, groups)
    isot_bodies, isot_titles = external.isot_fingerprints(data)
    amt = read_michigan(michigan, "fakeNewsDataset")
    amt_train, amt_valid, excluded_pairs = split_amt(amt, isot_bodies, isot_titles)
    def text_labels(rows):
        return np.array([normalize_text(row["text"]) for row in rows], dtype=object), np.array([r["label"] for r in rows])
    train_sets = [(bodies[train], labels[train]), text_labels(amt_train)]
    validation_sets = [(bodies[validation], labels[validation]), text_labels(amt_valid)]
    print("Fitting shared TF-IDF vocabulary and selecting regularization on validation.", flush=True)
    bundle = build_candidate(train_sets, validation_sets)
    model_file = dest / "pipeline.joblib"
    joblib.dump(bundle, model_file, compress=3)
    digest = hashlib.sha256(model_file.read_bytes()).hexdigest()
    pipeline, threshold = bundle["pipeline"], bundle["threshold"]
    vocab = pipeline.named_steps["tfidf"].vocabulary_
    def evaluate_set(split):
        texts, ys = split
        return evaluate(ys, pipeline.predict_proba(texts), eligibility(texts, vocab), threshold)
    metrics = {
        "model_sha256": digest, "isot_sha256": checksums,
        "michigan_archive_sha256": hashlib.sha256(michigan.read_bytes()).hexdigest(),
        "michigan_reference": "Pérez-Rosas et al., Automatic Detection of Fake News, COLING 2018",
        "model": "Shared-vocabulary TF-IDF + domain- and class-balanced logistic regression",
        "confidence_threshold": threshold, "regularization_C": pipeline.named_steps["classifier"].C,
        "vocabulary_size": len(vocab), "seed": SEED, "isot_preparation": counts,
        "split_sizes": {"isot_train": len(train), "amt_train": len(amt_train),
                        "isot_validation": len(validation), "amt_validation": len(amt_valid),
                        "isot_test": len(test)},
        "amt_overlap_pairs_removed": excluded_pairs,
        "threshold_rule": "Maximize equally weighted mean validation utility, +1 correct, -2 wrong, 0 uncertain. Require at least 25% coverage on each validation corpus.",
        "validation": {name: evaluate_set(split) for name, split in zip(["ISOT", "FakeNewsAMT"], validation_sets)},
        "isot_test": evaluate_set((bodies[test], labels[test])),
    }
    predict = partial(classify_many, bundle=bundle)
    excluded_bodies = isot_bodies | {external.fingerprint(r["text"]) for r in amt}
    excluded_titles = isot_titles | {external.fingerprint(r["title"]) for r in amt if len(r["title"].split()) >= 8}
    sources = {
        "Celebrity": read_michigan(michigan, "celebrityDataset"),
        "BuzzFeed-Webis": external.read_articles(external.verified_archive(data / "buzzfeed-webis")),
    }
    for name, rows in sources.items():
        held_out, excluded = external.select_articles(rows, excluded_bodies, excluded_titles)
        report = external.evaluate(held_out, predict=predict)
        report.update({"dataset": name, "model_sha256": digest, "exclusions": dict(excluded), "total": len(rows)})
        (dest / f"{name.lower()}_metrics.json").write_text(json.dumps(report, indent=2) + "\n")
        print(name, {k: report[k] for k in ("evaluated", "accuracy", "macro_f1", "coverage", "decided_accuracy")}, flush=True)
    (dest / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    print("Candidate", metrics["split_sizes"], "threshold", threshold, "C", metrics["regularization_C"])


if __name__ == "__main__":
    main()

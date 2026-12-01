"""Train and evaluate the local TF-IDF article classifier from the two ISOT CSVs."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from newscheck.model import MIN_WORDS, WORD, check_input, normalize_text

SEED = 42
TARGET_PRECISION = 0.97
NAMES = ["fake", "real"]


def load_corpus(folder):
    records = {}
    conflicts = set()
    counts = Counter()
    checksums = {}
    for label, name in enumerate(["Fake.csv", "True.csv"]):
        path = folder / name
        file_hash = sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1 << 20), b""):
                file_hash.update(block)
        checksums[name] = file_hash.hexdigest()
        with path.open(encoding="utf-8-sig", newline="") as source:
            for row in csv.DictReader(source):
                counts["raw"] += 1
                body = normalize_text(row["text"])
                if len(WORD.findall(body)) < MIN_WORDS:
                    counts["short_or_empty"] += 1
                    continue
                # Normalize punctuation and spacing before checking for copied articles.
                key = sha256(" ".join(re.findall(r"\w+", body)).encode()).hexdigest()
                if key in records:
                    counts["duplicate"] += 1
                    if records[key][2] != label:
                        conflicts.add(key)
                    continue
                title = " ".join(re.findall(r"\w+", normalize_text(row["title"])))
                # Different versions sharing a title stay on the same side of the split.
                records[key] = (body, title or key, label)
    for key in conflicts:
        del records[key]
    counts["conflicting_keys_removed"] = len(conflicts)
    counts["retained"] = len(records)
    bodies, groups, labels = zip(*records.values())
    return np.array(bodies, dtype=object), np.array(groups), np.array(labels), dict(counts), checksums


def make_split(labels, groups):
    folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    available, test = next(folds.split(labels, labels, groups))
    train_local, validation_local = next(folds.split(labels[available], labels[available], groups[available]))
    train, validation = available[train_local], available[validation_local]
    subsets = [set(groups[idx]) for idx in (train, validation, test)]
    if any(subsets[a] & subsets[b] for a, b in ((0, 1), (0, 2), (1, 2))):
        raise RuntimeError("A story group occurs in multiple splits.")
    return train, validation, test


def eligibility(texts, vocabulary):
    return np.array([check_input(text, vocabulary)[1] is None for text in texts])


def select_threshold(labels, probabilities, eligible):
    """Use the widest validation coverage meeting both class precision targets."""
    prediction = probabilities.argmax(axis=1)
    confidence = probabilities.max(axis=1)
    for threshold in np.arange(70, 100) / 100:
        keep = eligible & (confidence >= threshold)
        for label in (0, 1):
            selected = keep & (prediction == label)
            if selected.sum() < 20 or (labels[selected] == label).mean() < TARGET_PRECISION:
                break
        else:
            return float(threshold)
    return 1.01  # Abstain if validation supports no candidate threshold.


def evaluate(labels, probabilities, eligible, threshold):
    prediction = probabilities.argmax(axis=1)
    keep = eligible & (probabilities.max(axis=1) >= threshold)
    reports = classification_report(labels, prediction, labels=[0, 1], target_names=NAMES,
                                    output_dict=True, zero_division=0)
    return {
        "sample_count": len(labels),
        "accuracy": float(accuracy_score(labels, prediction)),
        "macro_f1": float(f1_score(labels, prediction, average="macro")),
        "confusion_matrix": confusion_matrix(labels, prediction, labels=[0, 1]).tolist(),
        "class_metrics": {name: reports[name] for name in NAMES},
        "coverage": float(keep.mean()),
        "decided_count": int(keep.sum()),
        "uncertain_count": int((~keep).sum()),
        "decided_accuracy": float((labels[keep] == prediction[keep]).mean()) if keep.any() else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts")
    args = parser.parse_args()
    print("Preparing and deduplicating ISOT articles.", flush=True)
    bodies, groups, labels, counts, checksums = load_corpus(args.data_dir)
    train, validation, test = make_split(labels, groups)
    print(f"Training on {len(train):,} articles; {len(validation):,} validation, {len(test):,} test.", flush=True)
    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(max_features=30_000, min_df=3, ngram_range=(1, 2),
                                  sublinear_tf=True, dtype=np.float64)),
        ("classifier", LogisticRegression(solver="liblinear", C=2, max_iter=300,
                                          class_weight="balanced", random_state=SEED)),
    ])
    pipeline.fit(bodies[train], labels[train])
    vocabulary = pipeline.named_steps["tfidf"].vocabulary_
    validation_proba = pipeline.predict_proba(bodies[validation])
    validation_eligible = eligibility(bodies[validation], vocabulary)
    threshold = select_threshold(labels[validation], validation_proba, validation_eligible)
    metrics = {
        "dataset": "ISOT Fake News Dataset (supplied True.csv and Fake.csv)",
        "input_sha256": checksums,
        "model": "TF-IDF (word unigrams/bigrams) + logistic regression",
        "sklearn_version": sklearn.__version__,
        "seed": SEED,
        "preparation": counts,
        "split_method": "Deduplicated cleaned bodies; stratified split grouped by normalized title. Same corpus and publishers across splits.",
        "split_sizes": {name: len(idx) for name, idx in (("train", train), ("validation", validation), ("test", test))},
        "split_class_counts": {name: {cls: int((labels[idx] == i).sum()) for i, cls in enumerate(NAMES)}
                               for name, idx in (("train", train), ("validation", validation), ("test", test))},
        "class_order": NAMES,
        "confidence_threshold": threshold,
        "target_validation_precision": TARGET_PRECISION,
        "validation": evaluate(labels[validation], validation_proba, validation_eligible, threshold),
        "test": evaluate(labels[test], pipeline.predict_proba(bodies[test]), eligibility(bodies[test], vocabulary), threshold),
    }
    args.output_dir.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=args.output_dir) as temporary:
        temp = Path(temporary)
        joblib.dump({"pipeline": pipeline, "threshold": threshold}, temp / "pipeline.joblib", compress=3)
        (temp / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
        for filename in ("pipeline.joblib", "metrics.json"):
            (temp / filename).replace(args.output_dir / filename)
    print(json.dumps({"threshold": threshold, "preparation": counts, "test": metrics["test"]}, indent=2))


if __name__ == "__main__":
    main()

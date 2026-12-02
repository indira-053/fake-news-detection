"""Compare ISOT, a two-corpus control, and a candidate trained with FA-KES."""

import argparse
from collections import Counter
import csv
from hashlib import md5, sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from sklearn.base import clone

import evaluate_external as external
from train import ROOT, SEED, eligibility, evaluate, load_corpus, make_split
from train_multisource import read_michigan, split_amt
from newscheck.model import ARTIFACT_PATH, load_bundle, normalize_text


FAKES_MD5 = "55d0ec452440a4ed46aac1e330b40e83"
SOURCE_MASS = 384
IDF_SAMPLES_PER_CLASS = 128


def long_title(row):
    title = row["title"]
    return external.fingerprint(title) if len(title.split()) >= 8 else None


def fingerprints(rows):
    return ({external.fingerprint(row["text"]) for row in rows},
            {title for row in rows if (title := long_title(row))})


def read_fakes(path):
    if md5(path.read_bytes()).hexdigest() != FAKES_MD5:
        raise ValueError("FA-KES file differs from the pinned Zenodo release.")
    with path.open(encoding="latin-1", newline="") as stream:
        return [
            {"id": row["unit_id"], "text": row["article_content"], "title": row["article_title"],
             "label": int(row["labels"]), "publisher": row["source"].strip().casefold(),
             "event": (row["date"].strip(), row["location"].strip().casefold()),
             "rating": "mostly true" if row["labels"] == "1" else "mostly false"}
            for row in csv.DictReader(stream)
        ]


def purge_related(rows, reserved):
    events = {r["event"] for r in reserved}
    titles = {title for r in reserved if (title := long_title(r))}
    return [r for r in rows if r["event"] not in events and long_title(r) not in titles]


def split_fakes(rows, excluded_bodies, excluded_titles):
    articles, exclusions = external.select_articles(rows, excluded_bodies, excluded_titles)
    publishers = np.random.default_rng(SEED).permutation(sorted({r["publisher"] for r in articles}))
    test_sources, validation_sources = set(publishers[:3]), set(publishers[3:6])
    test = [r for r in articles if r["publisher"] in test_sources]
    raw_validation = [r for r in articles if r["publisher"] in validation_sources]
    raw_train = [r for r in articles if r["publisher"] not in test_sources | validation_sources]
    validation = purge_related(raw_validation, test)
    train = purge_related(raw_train, test + validation)
    exclusions["validation_event_or_title_overlap"] = len(raw_validation) - len(validation)
    exclusions["training_event_or_title_overlap"] = len(raw_train) - len(train)
    return train, validation, test, dict(exclusions)


def text_labels(rows):
    return (np.array([normalize_text(r["text"]) for r in rows], dtype=object),
            np.array([int(r["rating"] == "mostly true") for r in rows]))


def model_scores(bundle, split):
    texts, _ = split
    pipeline = bundle["pipeline"]
    probabilities = pipeline.predict_proba(texts)
    usable = eligibility(texts, pipeline.named_steps["tfidf"].vocabulary_)
    return probabilities, usable


def choose_cutoff(bundle, validations):
    validation_scores = [(labels, *model_scores(bundle, (texts, labels)))
                         for texts, labels in validations]
    choices = []
    for cutoff in np.arange(50, 100) / 100:
        utilities = []
        for labels, probabilities, usable in validation_scores:
            keep = usable & (probabilities.max(axis=1) >= cutoff)
            if keep.mean() < 0.25:
                break
            correct = probabilities.argmax(axis=1) == labels
            utilities.append(np.mean(keep * np.where(correct, 1.0, -2.0)))
        if len(utilities) == len(validation_scores):
            choices.append((float(np.mean(utilities)), -float(cutoff)))
    if not choices:
        raise ValueError("No cutoff retained at least 25% of each validation corpus.")
    return -max(choices)[1]


def fit_candidate(training, validations):
    pipeline = clone(load_bundle()["pipeline"])
    pipeline.set_params(classifier__class_weight=None)
    idf_samples, weights = [], []
    for texts, labels in training:
        rng = np.random.default_rng(SEED)
        for label in (0, 1):
            available = np.flatnonzero(labels == label)
            if not len(available):
                raise ValueError("A training corpus is missing a class.")
            indices = rng.choice(available, min(IDF_SAMPLES_PER_CLASS, len(available)), replace=False)
            idf_samples.extend(texts[indices])
        weights.extend(SOURCE_MASS / (2 * np.bincount(labels)[labels]))
    tfidf = pipeline.named_steps["tfidf"].fit(idf_samples)
    texts = np.concatenate([x for x, _ in training])
    labels = np.concatenate([y for _, y in training])
    pipeline.named_steps["classifier"].fit(tfidf.transform(texts), labels, sample_weight=weights)
    bundle = {"pipeline": pipeline}
    bundle["threshold"] = choose_cutoff(bundle, validations)
    return bundle


def metrics(bundle, split):
    _, labels = split
    probabilities, usable = model_scores(bundle, split)
    cutoff = bundle["threshold"]
    scores = evaluate(labels, probabilities, usable, cutoff)
    predictions = probabilities.argmax(axis=1)
    decided = usable & (probabilities.max(axis=1) >= cutoff)
    false_fake = (labels == 1) & (predictions == 0)
    return {key: scores[key] for key in (
        "accuracy", "macro_f1", "coverage", "decided_count", "decided_accuracy", "confusion_matrix"
    )} | {"false_fake": int(false_fake.sum()),
          "decided_false_fake": int((decided & false_fake).sum()),
          "decided_fake": int((decided & (predictions == 0)).sum())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data/raw")
    parser.add_argument("--fa-kes-csv", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/article_extension_metrics.json")
    args = parser.parse_args()
    data = args.data_dir
    fakes_path = args.fa_kes_csv or data / "fa-kes/FA-KES-Dataset.csv"
    michigan_path = data / "michigan/fakeNewsDatasets.zip"
    buzz_path = external.verified_archive(data / "buzzfeed-webis")
    fakes = read_fakes(fakes_path)
    amt = read_michigan(michigan_path, "fakeNewsDataset")
    bodies, groups, labels, _, hashes = load_corpus(data)
    recorded_isot = json.loads((ROOT / "artifacts/metrics.json").read_text())["input_sha256"]
    if hashes != recorded_isot:
        raise ValueError("A local ISOT file differs from the deployed model's training manifest.")
    train, validation, test = make_split(labels, groups)
    isot_bodies, isot_titles = external.isot_fingerprints(data)
    amt_train, amt_valid, amt_excluded = split_amt(amt, isot_bodies, isot_titles)
    # Keep long duplicated AMT headlines on the same side of its paired validation split.
    _, amt_valid_titles = fingerprints(amt_valid)
    overlapping = {r["group"] for r in amt_train if long_title(r) in amt_valid_titles}
    amt_train = [r for r in amt_train if r["group"] not in overlapping]
    amt_bodies, amt_titles = fingerprints(amt)
    excluded_bodies, excluded_titles = isot_bodies | amt_bodies, isot_titles | amt_titles
    ftrain, fvalid, ftest, fakes_exclusions = split_fakes(fakes, excluded_bodies, excluded_titles)
    training = [(bodies[train], labels[train]), text_labels(amt_train), text_labels(ftrain)]
    validations = [(bodies[validation], labels[validation]), text_labels(amt_valid), text_labels(fvalid)]
    print("Fitting two- and three-source candidates with preselected settings.", flush=True)
    models = {"baseline": load_bundle(), "two_source": fit_candidate(training[:2], validations[:2]),
              "three_source": fit_candidate(training, validations)}

    fakes_bodies, fakes_titles = fingerprints(fakes)
    excluded_bodies |= fakes_bodies
    excluded_titles |= fakes_titles
    celeb = read_michigan(michigan_path, "celebrityDataset")
    celebrity, celebrity_exclusions = external.select_articles(celeb, excluded_bodies, excluded_titles)
    celeb_bodies, celeb_titles = fingerprints(celebrity)
    buzzfeed, buzzfeed_exclusions = external.select_articles(
        external.read_articles(buzz_path), excluded_bodies | celeb_bodies, excluded_titles | celeb_titles)
    holdouts = {"BuzzFeed–Webis": text_labels(buzzfeed), "Michigan Celebrity": text_labels(celebrity),
                "FA-KES held-out publishers": text_labels(ftest), "ISOT held-out": (bodies[test], labels[test])}
    evaluations = {}
    for name, split in holdouts.items():
        counts = np.bincount(split[1], minlength=2)
        evaluations[name] = {"total": len(split[1]), "class_counts": dict(zip(("fake", "real"), counts.tolist())),
                             "majority_accuracy": float(max(counts) / sum(counts)),
                             **{key: metrics(model, split) for key, model in models.items()}}
        print(name, {k: round(evaluations[name][k]["macro_f1"], 4) for k in models}, flush=True)
    report = {
        "seed": SEED, "source_mass": SOURCE_MASS, "idf_samples_per_class_per_source": IDF_SAMPLES_PER_CLASS,
        "isot_sha256": hashes, "fa_kes_md5": FAKES_MD5, "buzzfeed_md5": external.ARCHIVE_MD5,
        "michigan_sha256": sha256(michigan_path.read_bytes()).hexdigest(),
        "deployed_sha256": sha256(ARTIFACT_PATH.read_bytes()).hexdigest(),
        "thresholds": {key: model["threshold"] for key, model in models.items()},
        "split_sizes": {name: {"train": len(x[1]), "validation": len(v[1])}
                        for name, x, v in zip(("ISOT", "Michigan FakeNewsAMT", "FA-KES"), training, validations)},
        "fa_kes_sources": {key: sorted({r["publisher"] for r in rows})
                           for key, rows in (("train", ftrain), ("validation", fvalid), ("test", ftest))},
        "exclusions": {"fa_kes": fakes_exclusions, "amt_groups": sorted(set(amt_excluded) | overlapping),
                       "buzzfeed": dict(buzzfeed_exclusions), "celebrity": dict(celebrity_exclusions)},
        "evaluations": evaluations,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.output.parent, delete=False) as tmp:
        json.dump(report, tmp, indent=2, ensure_ascii=False)
        tmp.write("\n")
    Path(tmp.name).replace(args.output)


if __name__ == "__main__":
    main()

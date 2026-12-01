"""Evaluate the frozen ISOT model on journalist-rated BuzzFeed–Webis articles."""

import argparse
import csv
import hashlib
import json
import re
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from newscheck.model import classify_many, normalize_text

SOURCE = "https://zenodo.org/records/1239675"
ARCHIVE_MD5 = "5899194f95016cc90aae5e6d0e7e5042"
RATINGS = {"mostly true": "real", "mostly false": "fake"}
PREDICTIONS = {"Likely real": "real", "Likely fake": "fake"}
CLASSES = ["fake", "real"]


def verified_archive(directory):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "articles.zip"
    if not path.exists():
        url = f"{SOURCE}/files/articles.zip?download=1"
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as handle:
            temporary = Path(handle.name)
        try:
            urllib.request.urlretrieve(url, temporary)
            if hashlib.md5(temporary.read_bytes()).hexdigest() != ARCHIVE_MD5:
                raise ValueError("Download does not match the checksum on Zenodo.")
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    if hashlib.md5(path.read_bytes()).hexdigest() != ARCHIVE_MD5:
        raise ValueError(f"Unexpected checksum for {path}. See {SOURCE}.")
    return path


def fingerprint(text):
    words = " ".join(re.findall(r"\w+", normalize_text(text)))
    return hashlib.sha256(words.encode()).hexdigest() if words else None


def isot_fingerprints(directory):
    bodies, titles = set(), set()
    csv.field_size_limit(5_000_000)
    for filename in ["True.csv", "Fake.csv"]:
        with (directory / filename).open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                if body := fingerprint(row["text"]):
                    bodies.add(body)
                if len(row["title"].split()) >= 8:
                    titles.add(fingerprint(row["title"]))
    return bodies, titles


def article_text(value):
    # Some source pages interpreted UTF-8 as Latin-1. Repair only whole, valid byte sequences.
    def recover(match):
        return match.group().encode("latin-1").decode("utf-8")

    mojibake = (
        r"[\u00c2-\u00df][\u0080-\u00bf]|[\u00e1-\u00ec\u00ee-\u00ef][\u0080-\u00bf]{2}"
    )
    return " ".join(re.sub(mojibake, recover, value or "").split())


def read_articles(archive):
    articles = []
    with zipfile.ZipFile(archive) as zipped:
        for member in sorted(zipped.namelist()):
            if not member.endswith(".xml"):
                continue
            article = ET.fromstring(zipped.read(member))
            articles.append(
                {
                    "id": Path(member).stem,
                    "rating": article.findtext("veracity"),
                    "publisher": article.findtext("portal"),
                    "url": article.findtext("uri", ""),
                    "title": article_text(article.findtext("title")),
                    "text": article_text(article.findtext("mainText")),
                }
            )
    return articles


def select_articles(articles, isot_bodies, isot_titles):
    exclusions = Counter()
    seen = set()
    selected = []
    canonical = []
    for article in articles:
        if article["rating"] not in RATINGS:
            exclusions["nonbinary_rating"] += 1
            continue
        body_hash = fingerprint(article["text"])
        if not body_hash:
            exclusions["empty_body"] += 1
            continue
        canonical.append((body_hash, article))
    conflicting = set()
    labels = {}
    for body_hash, article in canonical:
        previous = labels.setdefault(body_hash, article["rating"])
        if previous != article["rating"]:
            conflicting.add(body_hash)
    for body_hash, article in canonical:
        if body_hash in conflicting:
            exclusions["conflicting_duplicate_labels"] += 1
            continue
        if body_hash in seen:
            exclusions["duplicate_external_body"] += 1
            continue
        seen.add(body_hash)
        if body_hash in isot_bodies:
            exclusions["same_isot_body"] += 1
            continue
        if (
            len(article["title"].split()) >= 8
            and fingerprint(article["title"]) in isot_titles
        ):
            exclusions["same_isot_title_8plus_words"] += 1
            continue
        selected.append(article)
    return selected, exclusions


def evaluate(articles, predict=classify_many):
    expected = [RATINGS[article["rating"]] for article in articles]
    predictions = predict([article["text"] for article in articles])
    forced = [PREDICTIONS[result["forced_label"]] for result in predictions]
    decided = [
        i for i, result in enumerate(predictions) if result["label"] in PREDICTIONS
    ]
    report = classification_report(
        expected, forced, labels=CLASSES, output_dict=True, zero_division=0
    )
    decided_counts = Counter(expected[i] for i in decided)
    examples = []
    for label in CLASSES:
        # Fixed archive order prevents hand-picking especially vivid errors.
        i = next(
            (idx for idx in decided if expected[idx] == label and forced[idx] != label),
            None,
        )
        if i is not None:
            article = articles[i]
            examples.append(
                {
                    key: article[key]
                    for key in ("id", "publisher", "rating", "title", "url")
                }
                | {"model_label": predictions[i]["label"]}
            )
    return {
        "evaluated": len(articles),
        "class_counts": dict(Counter(expected)),
        "accuracy": accuracy_score(expected, forced),
        "majority_class_accuracy": max(Counter(expected).values()) / len(expected),
        "macro_f1": report["macro avg"]["f1-score"],
        "confusion_labels": CLASSES,
        "confusion_matrix": confusion_matrix(expected, forced, labels=CLASSES).tolist(),
        "per_class": {
            label: {
                "precision": report[label]["precision"],
                "recall": report[label]["recall"],
                "f1": report[label]["f1-score"],
                "support": int(report[label]["support"]),
            }
            for label in CLASSES
        },
        "decided": len(decided),
        "uncertain": len(expected) - len(decided),
        "coverage": len(decided) / len(expected),
        "decided_class_counts": {label: decided_counts[label] for label in CLASSES},
        "decided_confusion_matrix": confusion_matrix(
            [expected[i] for i in decided], [forced[i] for i in decided], labels=CLASSES
        ).tolist(),
        "decided_accuracy": (
            accuracy_score([expected[i] for i in decided], [forced[i] for i in decided])
            if decided
            else None
        ),
        "examples": examples,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isot-dir", type=Path, default=ROOT / "data/raw")
    parser.add_argument(
        "--external-dir", type=Path, default=ROOT / "data/raw/buzzfeed-webis"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "artifacts/external_metrics.json"
    )
    args = parser.parse_args()
    archive = verified_archive(args.external_dir)
    articles = read_articles(archive)
    selected, exclusions = select_articles(articles, *isot_fingerprints(args.isot_dir))
    if not selected:
        raise ValueError("No eligible external articles to evaluate.")
    metrics = {
        "dataset": "BuzzFeed–Webis Fake News Corpus 2016",
        "source_url": SOURCE,
        "citation": "Potthast, Kiesel, Reinartz, Bevendorff & Stein (ACL 2018). https://aclanthology.org/P18-1022/",
        "label_note": "BuzzFeed journalists' mostly false and mostly true ratings map to fake and real. Mixed and nonfactual items are excluded.",
        "scope": "Different collection, nine political news publishers in September 2016. This tests source transfer within the same broad era.",
        "archive_md5": ARCHIVE_MD5,
        "model_sha256": hashlib.sha256(
            (ROOT / "artifacts/pipeline.joblib").read_bytes()
        ).hexdigest(),
        "archive_articles": len(articles),
        "original_rating_counts": dict(
            Counter(article["rating"] for article in articles)
        ),
        "exclusions": dict(exclusions),
        "overlap_method": "Compare normalized article bodies and titles of at least eight words against both original ISOT CSVs. Exact fingerprints cannot exclude all near-duplicates.",
        **evaluate(selected),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=args.output.parent, delete=False
    ) as fp:
        json.dump(metrics, fp, indent=2, ensure_ascii=False)
        fp.write("\n")
        temp = Path(fp.name)
    temp.replace(args.output)
    print(
        f"{metrics['evaluated']} articles: accuracy {metrics['accuracy']:.1%}, coverage {metrics['coverage']:.1%}."
    )


if __name__ == "__main__":
    main()

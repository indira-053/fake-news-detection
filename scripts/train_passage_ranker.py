"""Fit and evaluate a lexical evidence-sentence ranker on the official SciFact release."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import ssl
import sys
import tarfile
from tempfile import NamedTemporaryFile
import unicodedata
from urllib.request import urlopen

import certifi
import numpy as np
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from newscheck.passage_ranker import FEATURES, passage_features, ranked_indices


RELEASE = "https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz"
ARCHIVE_SHA256 = "11c621288d41ac144d29b13b0f8503b3820b7d6e8b1f6ff24dff335c196d76be"
FILES = {
    "claims_train.jsonl": "f4c8fa82d8bd0653a9cc8d61a6ea48c25eacea64e90af5dbf390ebb1b74372f0",
    "claims_dev.jsonl": "86f0435d08fdb65d1aa41d1472684f57e6e71930626497bdf4d7a9ec1a632217",
    "corpus.jsonl": "b8d6c89624cb2ed74dee8938effc4f5d8bd2086887880af8110d64be4ceade62",
}


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(tmp.name)
    try:
        with tmp:
            tmp.write(data)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def read_release(directory):
    if any(not (directory / name).is_file() for name in FILES):
        context = ssl.create_default_context(cafile=certifi.where())
        with urlopen(RELEASE, context=context, timeout=30) as response:
            archive = response.read()
        if hashlib.sha256(archive).hexdigest() != ARCHIVE_SHA256:
            raise ValueError("SciFact release checksum changed. Inspect the release before using it.")
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as bundle:
            for name in FILES:
                data = bundle.extractfile("data/" + name).read()
                write_atomic(directory / name, data)
    tables = {}
    for name, checksum in FILES.items():
        raw = (directory / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != checksum:
            raise ValueError(f"Unexpected checksum for {name}.")
        tables[name] = [json.loads(line) for line in raw.splitlines() if line.strip()]
    return tables


def case_examples(records, corpus):
    for record in records:
        annotations = record["evidence"]
        if not annotations:
            continue
        sentences = []
        gold = []
        for doc in record["cited_doc_ids"]:
            relevant = {i for rationale in annotations.get(str(doc), [])
                        for i in rationale["sentences"]}
            for i, sentence in enumerate(corpus[doc]):
                sentences.append(sentence)
                gold.append(i in relevant)
        if not any(gold):
            raise ValueError(f"Missing gold rationale for claim {record['id']}.")
        yield passage_features(record["claim"], sentences), np.asarray(gold)


def normalized_claim(record):
    return " ".join(unicodedata.normalize("NFKC", record["claim"]).casefold().split())


def disjoint_train(train, dev):
    # Splitting uses only reference IDs and claim identities, never development verdicts or rationales.
    dev_docs = {doc for record in dev for doc in record["cited_doc_ids"]}
    dev_claims = {normalized_claim(record) for record in dev}
    return [record for record in train
            if dev_docs.isdisjoint(record["cited_doc_ids"]) and normalized_claim(record) not in dev_claims]


def fit_ranker(examples):
    pairs, sample_weights = [], []
    for matrix, gold in examples:
        differences = [yes - no for yes in matrix[gold] for no in matrix[~gold]]
        if differences:
            # One vote per claim, irrespective of its number of sentences or gold rationales.
            pairs.extend(differences)
            sample_weights.extend([1 / len(differences)] * len(differences))
    pairs = np.asarray(pairs)
    n = len(pairs)
    model = LogisticRegression(C=10, fit_intercept=False, solver="lbfgs", max_iter=1000)
    model.fit(np.vstack([pairs, -pairs]), np.repeat([1, 0], n),
              sample_weight=np.tile(sample_weights, 2))
    return model.coef_[0], n


def evaluate(examples, weights):
    first_ranks = []
    for matrix, gold in examples:
        order = ranked_indices(matrix, weights)
        first_ranks.append(next(i for i, index in enumerate(order, 1) if gold[index]))
    ranks = np.asarray(first_ranks)
    first_hits = int((ranks == 1).sum())
    top_three_hits = int((ranks <= 3).sum())
    metrics = {
        "top1_hits": first_hits, "top3_hits": top_three_hits,
        "top1_rate": first_hits / len(examples), "top3_rate": top_three_hits / len(examples),
        "mean_reciprocal_rank": float((1 / ranks).mean()),
    }
    return metrics, ranks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data/raw/scifact")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts")
    args = parser.parse_args()
    release = read_release(args.data_dir)
    corpus = {r["doc_id"]: r["abstract"] for r in release["corpus.jsonl"]}
    train, dev = release["claims_train.jsonl"], release["claims_dev.jsonl"]
    eligible_train = disjoint_train(train, dev)
    fit_data = list(case_examples(eligible_train, corpus))
    weights, pair_count = fit_ranker(fit_data)
    dev_data = list(case_examples(dev, corpus))
    baseline = np.asarray([1.0] + [0.0] * (len(FEATURES) - 1))
    baseline_metrics, baseline_ranks = evaluate(dev_data, baseline)
    learned_metrics, learned_ranks = evaluate(dev_data, weights)
    metrics = {
        "dataset": "SciFact", "source": RELEASE, "input_sha256": FILES,
        "unit": "One claim ranked against all sentences of its preselected cited abstracts.",
        "corpus_documents": len(corpus), "official_train": len(train),
        "overlap_removed_train": len(train) - len(eligible_train),
        "train_with_rationale": len(fit_data),
        "train_with_positive_and_negative": sum(bool((~gold).any()) for _, gold in fit_data),
        "positive_negative_pairs": pair_count, "official_dev": len(dev),
        "dev_with_rationale": len(dev_data), "dev_without_rationale": len(dev) - len(dev_data),
        "candidate_sentences": sum(len(g) for _, g in dev_data),
        "gold_sentences": sum(int(g.sum()) for _, g in dev_data),
        "tfidf_cosine": baseline_metrics, "trained_ranker": learned_metrics,
        "top3_trained_only": int(((learned_ranks <= 3) & (baseline_ranks > 3)).sum()),
        "top3_baseline_only": int(((baseline_ranks <= 3) & (learned_ranks > 3)).sum()),
    }
    model = {"version": 1, "features": list(FEATURES), "weights": weights.tolist()}
    for name, content in (("passage_ranker.json", model), ("passage_metrics.json", metrics)):
        write_atomic(args.output_dir / name, (json.dumps(content, indent=2) + "\n").encode())
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()

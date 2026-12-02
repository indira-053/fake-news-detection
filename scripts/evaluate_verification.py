"""Evaluate local passage suggestions and cited answers on frozen claims and source pools."""

import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
from random import Random
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from newscheck.evidence import INDEX_PATH, canonical
from newscheck.passage_ranker import rank_passages
from newscheck.sources import find_source_notes, source_articles
from newscheck.stance import compare_passage, MODEL_REVISION, SCORE_THRESHOLD
from scripts.evaluate_claim_lookup import queries

PILOT = ROOT / "data/evaluation/later_news.json"
PILOT_KEY = ROOT / "data/evaluation/later_news_key.json"
VITAMINC_SHA = "7ad1808dbc30c62e0a1427a53022d0dfaff668a1fde3c4b612a2d266edd753ad"
LABELS = {
    "Suggests support": "supported",
    "Suggests contradiction": "refuted",
    "Inconclusive": "inconclusive",
}
DECISIVE = {"supported", "refuted"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value, *, exclusive=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = "x" if exclusive else "w"
    with path.open(mode, encoding="utf-8") as output:
        json.dump(value, output, indent=2, ensure_ascii=False)
        output.write("\n")


def domain(url):
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Source must have a public publisher URL.")
    return parsed.hostname.removeprefix("www.")


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def validated_pool(pack):
    """Keep later studies separate from the frozen dashboard reference collection."""
    articles = source_articles()
    known_ids = {s["id"] for s in articles}
    known_domains = {domain(s["url"]) for s in articles}
    archive = read(INDEX_PATH)["records"]
    review_urls = {r["url"].split("#")[0].rstrip("/") for r in archive}
    known_text = {canonical(r["claim"]) for r in archive}
    known_text.update(canonical(p) for s in articles for p in s["passages"])
    cutoff = max(date.fromisoformat(a["published"]) for a in articles)
    docs = [
        {"id": f'{a["id"]}#{i}', "text": t, "url": a["url"], "published": a["published"]}
        for a in articles
        for i, t in enumerate(a["passages"], 1)
    ]
    if not pack["claims"] or not pack["sources"]:
        raise ValueError("Include at least one claim and one candidate source.")
    for source in pack["sources"]:
        if (
            date.fromisoformat(source["published"]) <= cutoff
            or domain(source["url"]) in known_domains
            or source["url"].split("#")[0].rstrip("/") in review_urls
            or source["id"] in known_ids
            or not source["text"].strip()
        ):
            raise ValueError(
                f'Source is empty or overlaps the reference dates, publisher or event ID: {source["id"]}'
            )
    docs.extend(pack["sources"])
    if len({s["id"] for s in docs}) != len(docs):
        raise ValueError("Duplicate source ID.")
    if len({r["id"] for r in pack["claims"]}) != len(pack["claims"]):
        raise ValueError("Duplicate claim ID.")
    for row in pack["claims"]:
        claim = canonical(row["claim"])
        if not claim or claim in known_text or date.fromisoformat(row["as_of"]) <= cutoff:
            raise ValueError(
                f'Claim is empty, duplicated, already indexed or predates the holdout: {row["id"]}'
            )
        known_text.add(claim)
    return docs


def suggestion(claim, passage):
    try:
        return LABELS[compare_passage(claim, passage)]
    except ValueError as exc:
        if "-token limit" not in str(exc):
            raise
        return "inconclusive"


def predict(pack):
    docs = validated_pool(pack)
    rows = {}
    for case in pack["claims"]:
        available = [
            d for d in docs if date.fromisoformat(d["published"]) <= date.fromisoformat(case["as_of"])
        ]
        order = rank_passages(case["claim"], [d["text"] for d in available])
        citation = available[order[0]] if order else None
        rows[case["id"]] = {
            "claim": case["claim"],
            "as_of": case["as_of"],
            "eligible_passages": len(available),
            "verdict": suggestion(case["claim"], citation["text"]) if citation else "inconclusive",
            "citations": [citation["id"]] if citation else [],
        }
    return {
        "pack_sha256": digest(pack),
        "pool_sha256": digest(docs),
        "rows": rows,
        "model_revision": MODEL_REVISION,
        "threshold": SCORE_THRESHOLD,
    }


def score(pack, key, predictions):
    docs = validated_pool(pack)
    if predictions["pack_sha256"] != digest(pack) or predictions["pool_sha256"] != digest(docs):
        raise ValueError("The claim set or evidence pool has changed since predictions were recorded.")
    rows = predictions["rows"]
    ids = {c["id"] for c in pack["claims"]}
    lookup = {d["id"]: d for d in docs}
    if set(key) != ids or set(rows) != ids:
        raise ValueError("Gold, prediction and claim IDs must match exactly.")
    decisive = correct = eligible = top_hits = insufficient = 0
    for case in pack["claims"]:
        ref = key[case["id"]]
        row = rows[case["id"]]
        gold = set(ref["acceptable_sources"])
        if ref["verdict"] not in {"supported", "refuted", "insufficient", "conflicting"}:
            raise ValueError("Unknown gold verdict.")
        if row["verdict"] not in {"supported", "refuted", "inconclusive", "conflicting"}:
            raise ValueError("Unknown prediction.")
        if any(
            src not in lookup
            or date.fromisoformat(lookup[src]["published"]) > date.fromisoformat(case["as_of"])
            for src in [*gold, *row["citations"]]
        ):
            raise ValueError("Unrecognized or future-dated cited source.")
        if ref["verdict"] in DECISIVE and not gold:
            raise ValueError("Gold supported/refuted verdicts need an acceptable source.")
        if ref["verdict"] in DECISIVE:
            eligible += 1
            top_hits += bool(row["citations"] and row["citations"][0] in gold)
        if row["verdict"] in DECISIVE:
            decisive += 1
            correct += row["verdict"] == ref["verdict"] and bool(gold.intersection(row["citations"]))
        elif ref["verdict"] == "insufficient" and row["verdict"] == "inconclusive":
            insufficient += 1
    return {
        "total": len(ids),
        "decisive": decisive,
        "correct_with_citation": correct,
        "coverage": decisive / len(ids),
        "cited_precision": correct / decisive if decisive else None,
        "eligible_for_retrieval": eligible,
        "correct_top_source": top_hits,
        "insufficient_correct": insufficient,
    }


def reviewer_predictions(pack, reviews):
    docs = validated_pool(pack)
    labels = {
        "Supported": "supported",
        "Refuted": "refuted",
        "Insufficient evidence": "inconclusive",
        "Conflicting evidence": "conflicting",
    }
    by_claim = {canonical(c["claim"]): c for c in pack["claims"]}
    rows = {}
    for review in reviews:
        case = by_claim.get(canonical(review["claim"]))
        if case is None:
            continue
        if case["id"] in rows:
            raise ValueError("Select one reviewer decision per claim before scoring.")
        citations = []
        for item in review["citations"]:
            # The independently frozen source must be quoted in the recorded citation.
            for doc in docs:
                if (
                    doc["url"] == item["url"]
                    and date.fromisoformat(doc["published"]) <= date.fromisoformat(case["as_of"])
                    and canonical(doc["text"]) in canonical(item["text"])
                    and doc["id"] not in citations
                ):
                    citations.append(doc["id"])
        if review["reviewer_decision"] not in labels:
            raise ValueError("Unknown exported reviewer decision.")
        rows[case["id"]] = {"verdict": labels[review["reviewer_decision"]], "citations": citations}
    if len(rows) != len(by_claim):
        raise ValueError(
            "Every frozen claim needs a decision, including explicit insufficient-evidence decisions."
        )
    return {"pack_sha256": digest(pack), "pool_sha256": digest(docs), "rows": rows}


def news_notes():
    groups = defaultdict(Counter)
    for group, _, claim, _ in queries():
        if group == "control":
            continue
        decisions = {suggestion(claim, note["passage"]) for note in find_source_notes(claim)} & DECISIVE
        result = "mixed" if len(decisions) == 2 else next(iter(decisions), "inconclusive")
        groups[group][result] += 1
    return {group: dict(counts) for group, counts in groups.items()}


def vitamin_pairs(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != VITAMINC_SHA:
        raise ValueError("Expected the official VitaminC test.jsonl identified in the data notes.")
    cases = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    with path.open(encoding="utf-8") as records:
        for line in records:
            row = json.loads(line)
            if row["revision_type"] == "real" and row["label"] in {"SUPPORTS", "REFUTES"}:
                cases[row["case_id"]][row["claim"]][row["label"]].add(row["evidence"])
    eligible = []
    for case_id, group in sorted(cases.items()):
        for claim, labels in sorted(group.items()):
            support, refute = labels["SUPPORTS"], labels["REFUTES"]
            if len(support) == len(refute) == 1 and support != refute:
                eligible.append((case_id, claim, next(iter(support)), next(iter(refute))))
                break
    chosen = sorted(Random(42).sample(range(len(eligible)), 200))
    both = same = decisive = correct = 0
    for index in chosen:
        _, claim, support, refute = eligible[index]
        left, right = suggestion(claim, support), suggestion(claim, refute)
        same += left == right
        both += left == "supported" and right == "refuted"
        correct += (left == "supported") + (right == "refuted")
        decisive += (left in DECISIVE) + (right in DECISIVE)
    return {
        "pairs": len(chosen),
        "eligible_pairs": len(eligible),
        "seed": 42,
        "both_correct": both,
        "same_output": same,
        "decisive": decisive,
        "correct_decisive": correct,
        "input_sha256": VITAMINC_SHA,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    bench = modes.add_parser("benchmark", help="Reproduce three evaluation sets")
    bench.add_argument("--vitaminc", type=Path, required=True)
    bench.add_argument("--output", type=Path, default=ROOT / "artifacts/verification_metrics.json")
    pred = modes.add_parser("predict", help="Record suggestions before accessing an answer key")
    pred.add_argument("--pack", type=Path, required=True)
    pred.add_argument("--output", type=Path, required=True)
    judge = modes.add_parser("score", help="Score predicted relations or saved human decisions")
    judge.add_argument("--pack", type=Path, required=True)
    judge.add_argument("--key", type=Path, required=True)
    scores = judge.add_mutually_exclusive_group(required=True)
    scores.add_argument("--predictions", type=Path)
    scores.add_argument("--reviews", type=Path)
    args = parser.parse_args()
    if args.mode == "benchmark":
        pack = read(PILOT)
        predictions = predict(pack)
        later = score(pack, read(PILOT_KEY), predictions)
        later.update(
            events=len(pack["sources"]),
            pack_sha256=predictions["pack_sha256"],
            pool_sha256=predictions["pool_sha256"],
            cases=predictions["rows"],
        )
        result = {
            "model_revision": MODEL_REVISION,
            "model_threshold": SCORE_THRESHOLD,
            "later_news": later,
            "local_notes": news_notes(),
            "vitaminc": vitamin_pairs(args.vitaminc),
        }
        write(args.output, result)
    elif args.mode == "predict":
        write(args.output, predict(read(args.pack)), exclusive=True)
    else:
        pack = read(args.pack)
        predictions = (
            read(args.predictions)
            if args.predictions
            else reviewer_predictions(pack, read(args.reviews))
        )
        print(json.dumps(score(pack, read(args.key), predictions), indent=2))


if __name__ == "__main__":
    main()

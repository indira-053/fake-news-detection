"""Run fixed, author-written queries through the dashboard's local evidence libraries."""

import argparse
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from newscheck.evidence import INDEX_PATH, search_reviews
from newscheck.candidates import CANDIDATE_PATH, candidate_documents, find_candidates
from newscheck.passage_ranker import MODEL_PATH
from newscheck.sources import SOURCE_PATH, find_source_notes, source_articles


@dataclass(frozen=True)
class SourceCase:
    article: str
    passage: int  # zero-based index of the note that addresses the tested detail
    paraphrase: str
    original_detail: str
    changed_detail: str


# A fixed pair per document. Replacing one literal holds the rest of each query constant.
PAIRS = [
    SourceCase("bengaluru-pink-line", 0,
               "Travelling on the Pink Line between Kalena Agrahara and Tavarekere covers 7.5 kilometres.",
               "7.5", "21.26"),
    SourceCase("turin-atp-finals", 0,
               "In Turin, Alexander Zverev lost the ATP Finals title match to Carlos Alcaraz.",
               "Carlos Alcaraz", "Jannik Sinner"),
    SourceCase("booker-prize-2026", 0,
               "The End of Everything earned M. John Harrison the Booker in 2026.",
               "2026", "2024"),
    SourceCase("europa-clipper-earth-flyby", 0,
               "NASA expected Europa Clipper to use Earth's gravity on December 3, 2026.",
               "December 3", "December 9"),
    SourceCase("wmo-climate-cop31", 0,
               "For the first nine months of 2026, WMO put global temperatures roughly 1.47 degrees Celsius above the 1850–1900 baseline.",
               "1.47", "0.47"),
    SourceCase("bengaluru-mumbai-sleeper", 0,
               "Ashwini Vaishnaw launched the Vande Bharat overnight service linking Bengaluru and Mumbai on November 1, 2026.",
               "November 1", "November 15"),
    SourceCase("mexico-textile-atlas", 1,
               "The 2025 consultations for Mexico’s textile atlas involved craftspeople from 205 municipalities.",
               "205", "305"),
    SourceCase("python-315-release", 2,
               "Python 3.15 added frozendict as a built-in type.",
               "added", "did not add"),
    SourceCase("mysuru-led-planetarium", 0,
               "Narendra Modi opened the COSMOS planetarium in Mysuru on November 13, 2026.",
               "Narendra Modi", "Rahul Gandhi"),
]

# These address details absent from the nine source documents' local notes.
UNCOVERED = {
    "ballari-road-ban": "Bengaluru Traffic Police banned goods vehicles on Ballari Road for 18 months during construction near Mehkri Circle.",
    "pink-line-cards": "Bengaluru’s Pink Line began accepting contactless bank cards at every station in November 2026.",
    "tennis-donation": "In Turin, Carlos Alcaraz donated his 2026 ATP Finals prize money to a local hospital.",
    "kochi-ferry": "On 10 November 2026 a ferry linking Kochi and Vypin introduced midnight sailings.",
    "python-budget": "The 2026 Python release team doubled the project's security-audit budget for the next year.",
    "pune-tyres": "A November 2026 trial in Pune measured quieter traffic after buses switched to new tyres.",
}

SOURCE_CONTROL = "The Python release team announced the final version of Python 3.15.0 on 9 October 2026."
REVIEW_CONTROL = "In a letter to Steve Jobs, Sean Connery refused to appear in an apple commercial."


def queries():
    for case in PAIRS:
        if case.paraphrase.count(case.original_detail) != 1:
            raise ValueError(f"Expected one editable detail in {case.article}.")
        yield "paraphrase", case.article, case.paraphrase, case
        yield ("changed_detail", case.article,
               case.paraphrase.replace(case.original_detail, case.changed_detail), case)
    for name, query in UNCOVERED.items():
        yield "outside_notes", name, query, None
    yield "control", "copied-source-note", SOURCE_CONTROL, None
    yield "control", "copied-archived-claim", REVIEW_CONTROL, None
    yield "control", "altered-archived-claim", REVIEW_CONTROL.replace("refused", "agreed"), None


def measure(query, case, articles):
    # Use dashboard defaults including the per-document limit of one displayed note.
    notes = find_source_notes(query)
    reviews = search_reviews(query)
    row = {
        "sources": [
            f"{n['article']['id']}#{n['article']['passages'].index(n['passage']) + 1}"
            for n in notes
        ],
        "reviews": [r["url"] for r in reviews],
        "candidate_documents": [r["url"] for r in find_candidates(query)],
        "exact_note": any(n["exact"] for n in notes),
        "exact_review": any(r["match"] == "same wording" for r in reviews),
    }
    if case:
        gold = articles[case.article]["passages"][case.passage]
        row["target_article_rank"] = next((i for i, n in enumerate(notes, 1)
                                           if n["article"]["id"] == case.article), None)
        row["target_note_rank"] = next((i for i, n in enumerate(notes, 1)
                                        if n["article"]["id"] == case.article and n["passage"] == gold), None)
    return row


def tally(rows):
    exact = sum(r["exact_note"] or r["exact_review"] for r in rows)
    leads = sum(bool(r["sources"] or r["reviews"] or r["candidate_documents"]) for r in rows)
    return {
        "queries": len(rows),
        "with_source_lead": sum(bool(r["sources"]) for r in rows),
        "with_review_lead": sum(bool(r["reviews"]) for r in rows),
        "with_candidate_lead": sum(bool(r["candidate_documents"]) for r in rows),
        "exact_wording": exact,
        "related_only": leads - exact,
        "no_leads": len(rows) - leads,
    }


def evaluate():
    articles = {a["id"]: a for a in source_articles()}
    results = defaultdict(dict)
    for group, name, query, case in queries():
        results[group][name] = measure(query, case, articles)
    counts = {group: tally(rows.values()) for group, rows in results.items()}
    for group in ("paraphrase", "changed_detail"):
        rows = list(results[group].values())
        for target in ("article", "note"):
            ranks = [r[f"target_{target}_rank"] for r in rows]
            counts[group][f"target_{target}_at_1"] = ranks.count(1)
            counts[group][f"target_{target}_in_top_3"] = sum(r is not None for r in ranks)
    inputs = [SOURCE_PATH, INDEX_PATH, CANDIDATE_PATH, MODEL_PATH, Path(__file__).resolve(),
              *(ROOT / "newscheck" / f"{name}.py" for name in ("evidence", "sources", "passage_ranker", "candidates"))]
    return {
        "purpose": "Author-designed local claim lookup diagnostic. Counts measure retrieval.",
        "sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                   if p.exists() else None for p in inputs},
        "collection": {"source_documents": len(articles),
                       "candidate_documents": len(candidate_documents()),
                       "source_notes": sum(len(a["passages"]) for a in articles.values()),
                       "archived_reviews": len(json.loads(INDEX_PATH.read_text())["records"])},
        "counts": counts,
        "cases": dict(results),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/claim_lookup_metrics.json")
    path = parser.parse_args().output
    metrics = evaluate()
    path.write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(metrics["counts"], indent=2))

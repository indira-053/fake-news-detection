"""Build a portable subset of the AVeriTeC metadata for offline review lookup."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parents[1]
SOURCE = "https://fever.ai/dataset/averitec.html"
LICENSE = "https://creativecommons.org/licenses/by-nc/4.0/"
VERSION = "caff402842175276256f21e70fc55d42c8b7eee1"
CREDIT = (
    "Michael Schlichtkrull, Zhijiang Guo and Andreas Vlachos, AVeriTeC (NeurIPS 2023)."
)


def reviewer_url(url):
    if not isinstance(url, str):
        return "", ""
    url = url.strip()
    match = re.match(
        r"https?://(?:web\.)?archive\.org/web/[^/]+/(https?://.+)", url, re.I
    )
    original = match.group(1) if match else url
    parsed = urlsplit(original)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return "", ""
    if parsed.hostname in {"web.archive.org", "archive.org"}:
        return "", ""
    return parsed.hostname.removeprefix("www."), url


def research_links(row, review_url):
    links = []
    seen = set()
    for item in row.get("questions", []):
        question = (item.get("question") or "").strip()
        for answer in item.get("answers", []):
            domain, url = reviewer_url(answer.get("source_url"))
            if question and url and url != review_url and (question, url) not in seen:
                links.append({"question": question, "publisher": domain, "url": url})
                seen.add((question, url))
    return links


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "files",
        nargs="+",
        type=Path,
        help="Original AVeriTeC train.json and/or dev.json",
    )
    parser.add_argument(
        "--output", type=Path, default=BASE / "artifacts/claim_reviews.json"
    )
    args = parser.parse_args()
    records = []
    seen = set()
    input_files = []
    for path in args.files:
        raw = path.read_bytes()
        input_files.append(
            {"name": path.name, "sha256": hashlib.sha256(raw).hexdigest()}
        )
        for row in json.loads(raw):
            claim = (row.get("claim") or "").strip()
            label = (row.get("label") or "").strip()
            publisher, url = reviewer_url(row.get("fact_checking_article"))
            key = (claim.casefold(), url, label)
            if not claim or not label or not url or key in seen:
                continue
            seen.add(key)
            records.append(
                {
                    "claim": claim,
                    "rating": label,
                    "publisher": publisher,
                    "url": url,
                    "date": row.get("claim_date") or "",
                    "research_links": research_links(row, url),
                }
            )
    if not records:
        raise ValueError("No eligible claim records in the input.")
    output = {
        "dataset": "AVeriTeC",
        "credit": CREDIT,
        "source_url": SOURCE,
        "license": LICENSE,
        "source_revision": VERSION,
        "inputs": input_files,
        "changes": "Selected the claim, label, estimated date and review URL. Retained annotated research questions and their cited source URLs. Derived publisher domains. Removed incomplete entries and duplicate claim, page and label triples.",
        "records": records,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        "w", dir=args.output.parent, encoding="utf-8", delete=False
    ) as fp:
        json.dump(output, fp, ensure_ascii=False, separators=(",", ":"))
        fp.write("\n")
        temp = Path(fp.name)
    temp.replace(args.output)
    print(f"Indexed {len(records)} claim records from {len(input_files)} file(s).")


if __name__ == "__main__":
    main()

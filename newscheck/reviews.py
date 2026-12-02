"""Store human decisions and their cited passages on the machine running NewsCheck."""

from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit


DECISIONS = ("Supported", "Refuted", "Insufficient evidence", "Conflicting evidence")
DEFAULT_DB = Path(__file__).resolve().parents[1] / "local" / "reviews.sqlite3"


def database_path():
    return Path(os.environ.get("NEWSCHECK_REVIEW_DB", DEFAULT_DB))


def save_review(claim, decision, reason, citations):
    claim, reason = claim.strip(), reason.strip()
    if not claim or decision not in DECISIONS or not reason:
        raise ValueError("Choose a decision and explain your reasoning before saving.")
    clean = []
    seen = set()
    for item in citations:
        url, passage = item["url"].strip(), item["text"].strip()
        address = urlsplit(url)
        if address.scheme not in ("https", "http") or not address.hostname or not passage:
            raise ValueError("Each citation needs a source link and a passage.")
        if (url, passage) not in seen:
            seen.add((url, passage))
            clean.append({**item, "url": url, "text": passage})
    if decision in ("Supported", "Refuted") and not clean:
        raise ValueError("Select a cited passage for this decision.")
    if decision == "Conflicting evidence" and len(clean) < 2:
        raise ValueError("Select at least two passages and explain which details conflict.")
    clean.sort(key=lambda item: (item["url"], item["text"]))
    record = {"claim": claim, "reviewer_decision": decision, "reason": reason, "citations": clean}
    content = json.dumps(record, sort_keys=True, ensure_ascii=False)
    identity = sha256(content.encode("utf-8")).hexdigest()
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS reviews (id TEXT PRIMARY KEY, saved TEXT NOT NULL, content TEXT NOT NULL)")
        db.execute("INSERT OR IGNORE INTO reviews VALUES (?, ?, ?)",
                   (identity, datetime.now(timezone.utc).isoformat(timespec="seconds"), content))
    return identity


def saved_reviews():
    path = database_path()
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path, timeout=10)) as db:
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='reviews'").fetchone()
        if not exists:
            return []
        rows = db.execute("SELECT id, saved, content FROM reviews ORDER BY saved DESC, rowid DESC")
        return [{"id": uid, "saved_utc": saved, **json.loads(content)} for uid, saved, content in rows]

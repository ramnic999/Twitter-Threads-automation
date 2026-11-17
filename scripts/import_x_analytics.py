"""FREE X RESULTS: imports the CSV you download from X Analytics (X Premium) into queue/queue.json.

Usage: python scripts/import_x_analytics.py path/to/export.csv
Matches each row to our posts by post id (from the X link) or by text, and saves
views / likes / replies / reposts / bookmarks / profile visits / new follows as "x_metrics".
Column names vary a little between exports, so they are matched by keywords.
"""

import csv
import re
import sys

from common import load_queue, post_text, save_queue

FIELDS = {  # our name: words to look for in the CSV header (first match wins)
    "id": ["post id", "tweet id", "id"],
    "text": ["post text", "tweet text", "text"],
    "views": ["impressions", "views"],
    "likes": ["likes"],
    "replies": ["replies"],
    "reposts": ["reposts", "retweets"],
    "quotes": ["quotes"],
    "bookmarks": ["bookmarks"],
    "profile_visits": ["profile visits", "user profile clicks"],
    "new_follows": ["new follows", "follows"],
}


def find_columns(header: list[str]) -> dict:
    cols = {}
    low = [h.strip().lower() for h in header]
    for name, words in FIELDS.items():
        for w in words:
            idx = next((i for i, h in enumerate(low) if h == w), None)
            if idx is None:
                idx = next((i for i, h in enumerate(low) if w in h), None)
            if idx is not None:
                cols[name] = idx
                break
    return cols


def number(v: str) -> int:
    v = re.sub(r"[^\d.]", "", v or "")
    return int(float(v)) if v else 0


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", (t or "").lower()).strip()[:100]


def main(path: str):
    queue = load_queue()
    posted = [p for p in queue["posts"] if p.get("status") == "posted" and p.get("x_url")]
    by_id = {p["x_url"].rstrip("/").split("/")[-1]: p for p in posted}
    by_text = {norm(post_text(p)): p for p in posted}
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    cols = find_columns(rows[0])
    print("Columns found:", {k: rows[0][v] for k, v in cols.items()})
    matched = 0
    for row in rows[1:]:
        get = lambda k: row[cols[k]] if k in cols and cols[k] < len(row) else ""
        p = by_id.get(re.sub(r"\D", "", get("id"))) or by_text.get(norm(get("text")))
        if not p:
            continue
        p["x_metrics"] = {k: number(get(k)) for k in FIELDS if k not in ("id", "text") and k in cols}
        matched += 1
        print(p["id"], p["x_metrics"])
    save_queue(queue)
    print(f"Imported X results for {matched} of our posts.")


if __name__ == "__main__":
    main(sys.argv[1])

"""RESULTS: reads how each published post did on Threads (views, likes, replies, reposts, quotes)
and saves the numbers on the post in queue/queue.json. The generator then learns from the top 5
and bottom 5 posts. Free (Threads Insights). The same text goes to X, so Threads numbers are enough.

Needs the Threads permission "threads_manage_insights" in the token.
"""

import os
import sys
from datetime import datetime, timezone

import requests

from common import load_queue, post_text, save_queue

API = "https://graph.threads.net/v1.0"
METRICS = "views,likes,replies,reposts,quotes"


def get(path: str, **params) -> dict:
    params["access_token"] = os.environ["THREADS_ACCESS_TOKEN"].strip()
    r = requests.get(f"{API}/{path}", params=params, timeout=30)
    if not r.ok:
        raise RuntimeError(f"Threads said {r.status_code}: {r.text[:300]}")
    return r.json()


def my_recent_threads(limit_pages: int = 4) -> list[dict]:
    """The account's own posts (id, permalink, text), newest first."""
    out, params = [], {"fields": "id,permalink,text,timestamp", "limit": 50}
    data = get("me/threads", **params)
    for _ in range(limit_pages):
        out += data.get("data", [])
        after = data.get("paging", {}).get("cursors", {}).get("after")
        if not after or not data.get("paging", {}).get("next"):
            break
        data = get("me/threads", after=after, **params)
    return out


def main():
    queue = load_queue()
    posted = [p for p in queue["posts"] if p.get("status") == "posted" and p.get("threads_url")]
    if not posted:
        print("No published posts yet.")
        return
    # Older posts were saved without their Threads id: find it by link or text.
    by_link, by_text = {}, {}
    if any(not p.get("threads_id") for p in posted):
        for t in my_recent_threads():
            by_link[t.get("permalink", "").rstrip("/")] = t["id"]
            by_text[(t.get("text") or "").strip()[:120]] = t["id"]

    updated, failed = 0, 0
    for p in posted:
        tid = p.get("threads_id") or by_link.get(p["threads_url"].rstrip("/")) or by_text.get(post_text(p).strip()[:120])
        if not tid:
            continue
        p["threads_id"] = tid
        try:
            data = get(f"{tid}/insights", metric=METRICS)
        except RuntimeError as e:
            failed += 1
            print(f"{p['id']}: {e}")
            if "permission" in str(e).lower() or "(#10)" in str(e):
                sys.exit("The Threads token is missing the 'threads_manage_insights' permission. "
                         "Add it in the Meta app and reconnect Threads (see README).")
            continue
        m = {item["name"]: (item.get("values") or [{}])[0].get("value", item.get("total_value", {}).get("value", 0))
             for item in data.get("data", [])}
        p["metrics"] = {k: int(m.get(k) or 0) for k in METRICS.split(",")}
        p["metrics_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        updated += 1
        print(f"{p['id']}: {p['metrics']}")
    save_queue(queue)
    print(f"Updated results for {updated} post(s). Failed: {failed}.")


if __name__ == "__main__":
    main()

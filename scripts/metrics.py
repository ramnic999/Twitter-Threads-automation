"""RESULTS: reads how each published post did, separately on Threads and on X, and saves the
numbers on the post in queue/queue.json ("metrics" = Threads, "x_metrics" = X).
The generator then learns what works on EACH platform (top 5 / bottom 5 per platform).

- Threads: free (Threads Insights), refreshed daily. Needs the "threads_manage_insights" permission.
- X: read ONCE per post, when it is 2+ days old (X charges about $0.005 per post read,
  so about $0.10 a week from the X credit). Turn off with "read_x_metrics": false in config/settings.json.
"""

import os
import sys
from datetime import datetime, timezone

import requests
from requests_oauthlib import OAuth1Session

from common import load_queue, load_settings, load_state, post_text, save_queue, save_state

X_MONTHLY_READ_CAP = 180  # X charges ~$0.005 per post read -> max ~$0.90/month (owner's limit: $1)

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


def read_x(queue: dict) -> None:
    """X public metrics, once per post, when the post is at least 2 days old."""
    from datetime import timedelta
    now = datetime.now(timezone.utc)
    todo = []
    for p in queue["posts"]:
        if p.get("status") != "posted" or not p.get("x_url") or p.get("x_metrics"):
            continue
        posted_utc = p.get("posted_utc")
        if posted_utc and now - datetime.fromisoformat(posted_utc) < timedelta(days=2):
            continue
        if not posted_utc and (p.get("created_at") or "") > (now - timedelta(days=2)).strftime("%Y-%m-%d"):
            continue
        todo.append(p)
    if not todo:
        print("X: nothing old enough to read yet.")
        return
    state = load_state()
    month = now.strftime("%Y-%m")
    used = state.get("x_reads", {}).get(month, 0)
    room = X_MONTHLY_READ_CAP - used
    if room <= 0:
        print(f"X: monthly read cap reached ({used} reads this month). Skipping until next month.")
        return
    todo = todo[:min(room, 100)]
    session = OAuth1Session(os.environ["X_API_KEY"].strip(), client_secret=os.environ["X_API_SECRET"].strip(),
                            resource_owner_key=os.environ["X_ACCESS_TOKEN"].strip(),
                            resource_owner_secret=os.environ["X_ACCESS_TOKEN_SECRET"].strip())
    ids = {p["x_url"].rstrip("/").split("/")[-1]: p for p in todo}
    r = session.get("https://api.x.com/2/tweets", timeout=30,
                    params={"ids": ",".join(list(ids)[:100]), "tweet.fields": "public_metrics"})
    if not r.ok:
        print(f"X said {r.status_code}: {r.text[:300]}")
        return
    data = r.json().get("data", [])
    state.setdefault("x_reads", {})[month] = used + len(data)
    save_state(state)
    print(f"X: read {len(data)} posts (~${len(data) * 0.005:.3f}). This month: {used + len(data)} reads "
          f"(~${(used + len(data)) * 0.005:.2f} of the $1 cap).")
    for t in data:
        m = t.get("public_metrics", {})
        p = ids[t["id"]]
        p["x_metrics"] = {"views": m.get("impression_count", 0), "likes": m.get("like_count", 0),
                          "replies": m.get("reply_count", 0), "reposts": m.get("retweet_count", 0),
                          "quotes": m.get("quote_count", 0), "bookmarks": m.get("bookmark_count", 0)}
        print(f"{p['id']} X: {p['x_metrics']}")


def main():
    queue = load_queue()
    if load_settings().get("read_x_metrics", True) and os.getenv("X_API_KEY"):
        read_x(queue)
        save_queue(queue)
    # Older posts were saved without their Threads id: find it by link or text.
    by_link, by_text = {}, {}
    mine = my_recent_threads()
    for t in mine:
        by_link[t.get("permalink", "").rstrip("/")] = t["id"]
        by_text[(t.get("text") or "").strip()[:120]] = t["id"]
    # Posts the owner wrote by hand on Threads: add them so the generator learns from them too.
    known = {p.get("threads_id") for p in queue["posts"]} | {
        by_link.get((p.get("threads_url") or "").rstrip("/")) for p in queue["posts"]} | {
        by_text.get(post_text(p).strip()[:120]) for p in queue["posts"]}
    for t in mine:
        if t["id"] not in known and (t.get("text") or "").strip():
            queue["posts"].append({
                "id": f"manual-{t['id']}", "status": "posted", "text": t["text"], "format": "manual",
                "source": "manual", "cta": "none", "story_id": "none", "created_at": t.get("timestamp", "")[:10],
                "posted_at": t.get("timestamp"), "x_url": None, "threads_url": t.get("permalink"),
                "threads_id": t["id"], "metrics": None, "error": None, "warnings": []})
            print(f"Added hand-written post manual-{t['id']}")
    posted = [p for p in queue["posts"] if p.get("status") == "posted" and p.get("threads_url")]
    if not posted:
        print("No published posts yet.")
        return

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

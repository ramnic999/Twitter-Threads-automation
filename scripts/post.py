"""POSTER: publishes the next approved post to X and Threads.

GitHub runs this every hour. Each time it:
1. Checks the clock (UK time). If it's not one of your posting times, it stops.
2. Takes the first post in queue.json with status "approved".
   (No approved post = does nothing. It never posts "pending" ones.)
3. Posts it to X and Threads.
4. Marks it "posted" with the links and time, or "failed" with the error.

Run with --now to skip the clock check (the manual "run now" button does this).
DRY_RUN=true: shows which post it would publish, posts nothing, changes nothing.
"""

import os
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from requests_oauthlib import OAuth1Session

from common import (
    capitalize, post_text, is_dry_run, load_queue, load_settings, load_state, now_in, save_queue,
    save_state, text_problems,
)

# If GitHub runs late, a slot can still be posted up to this long after its time.
LATE_WINDOW = timedelta(hours=2)
THREADS_API = "https://graph.threads.net/v1.0"


def due_slot(settings, state):
    """Returns the posting slot that is due right now, or None."""
    tz = ZoneInfo(settings["posting"]["timezone"])
    now = datetime.now(tz)
    last = state.get("last_slot")
    due = None
    for day in (now.date() - timedelta(days=1), now.date()):
        for t in settings["posting"]["times"]:
            h, m = map(int, t.split(":"))
            slot = datetime(day.year, day.month, day.day, h, m, tzinfo=tz)
            key = slot.strftime("%Y-%m-%d %H:%M")
            if slot <= now < slot + LATE_WINDOW and (last is None or key > last):
                due = key
    return due


def post_to_x(text: str) -> str:
    session = OAuth1Session(
        os.environ["X_API_KEY"].strip(),
        client_secret=os.environ["X_API_SECRET"].strip(),
        resource_owner_key=os.environ["X_ACCESS_TOKEN"].strip(),
        resource_owner_secret=os.environ["X_ACCESS_TOKEN_SECRET"].strip(),
    )
    r = session.post("https://api.x.com/2/tweets", json={"text": text}, timeout=30)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"X said {r.status_code}: {r.text[:300]}")
    return f"https://x.com/i/web/status/{r.json()['data']['id']}"


def post_to_threads(text: str, topic_tag: str | None) -> tuple[str, str]:
    """Returns (link, post id). The id is used later to read the post's Insights."""
    token = os.environ["THREADS_ACCESS_TOKEN"]
    # Step 1: create the post (not visible yet).
    data = {"media_type": "TEXT", "text": text, "access_token": token}
    if topic_tag:
        data["topic_tag"] = topic_tag  # Threads' topic label (not a hashtag in the text)
    r = requests.post(f"{THREADS_API}/me/threads", timeout=30, data=data)
    if r.status_code != 200:
        raise RuntimeError(f"Threads (create) said {r.status_code}: {r.text[:300]}")
    creation_id = r.json()["id"]
    time.sleep(5)  # Meta recommends a short wait before publishing.
    # Step 2: publish it.
    r = requests.post(f"{THREADS_API}/me/threads_publish", timeout=30, data={
        "creation_id": creation_id, "access_token": token})
    if r.status_code != 200:
        raise RuntimeError(f"Threads (publish) said {r.status_code}: {r.text[:300]}")
    post_id = r.json()["id"]
    # Step 3: get the link.
    r = requests.get(f"{THREADS_API}/{post_id}", timeout=30, params={
        "fields": "permalink", "access_token": token})
    link = r.json().get("permalink", f"threads post id {post_id}") if r.ok else f"threads post id {post_id}"
    return link, post_id


def main():
    settings = load_settings()
    state = load_state()
    dry_run = is_dry_run()
    force = "--now" in sys.argv

    slot = due_slot(settings, state)
    if not force and slot is None:
        print("Not a posting time right now. Nothing to do.")
        return

    queue = load_queue()
    post = next((p for p in queue["posts"] if p.get("status") == "approved"), None)
    if post is None:
        print("No approved posts in the queue. Nothing posted.")
        return

    text = capitalize(post_text(post))
    print(f"Post {post['id']} is next:\n{text}")
    problems = text_problems(text, settings.get("max_chars", 450))
    too_long = [p for p in problems if "chars" in p or "empty" in p]

    if dry_run:
        print("\nDRY_RUN: nothing was posted." + (f" Would fail: {too_long}" if too_long else ""))
        return

    # Mark the slot as used first, so a crash can never cause a double post.
    if slot:
        state["last_slot"] = slot
        save_state(state)

    if too_long:
        post["status"] = "failed"
        post["error"] = "; ".join(too_long)
        save_queue(queue)
        sys.exit(f"Post {post['id']} broke a hard limit: {post['error']}")

    errors = []
    platforms = settings["platforms"]
    # A platform that already has a link is skipped, so a retried post
    # never shows up twice on the same platform.
    if "x" in platforms and not post.get("x_url"):
        try:
            post["x_url"] = post_to_x(text)
            print(f"X: {post['x_url']}")
        except KeyError as e:
            errors.append(f"X: missing GitHub secret {e}")
        except Exception as e:
            errors.append(f"X: {e}")
        save_queue(queue)
    if "threads" in platforms and not post.get("threads_url"):
        try:
            post["threads_url"], post["threads_id"] = post_to_threads(text, settings.get("threads_topic_tag"))
            print(f"Threads: {post['threads_url']}")
        except KeyError as e:
            errors.append(f"Threads: missing GitHub secret {e}")
        except Exception as e:
            errors.append(f"Threads: {e}")

    post["posted_at"] = now_in(settings["posting"]["timezone"]).strftime("%Y-%m-%d %H:%M %Z")
    post["posted_utc"] = datetime.now(ZoneInfo("UTC")).isoformat()
    if errors:
        post["status"] = "failed"
        post["error"] = " | ".join(errors)
    else:
        post["status"] = "posted"
        post["error"] = None
    save_queue(queue)

    if errors:
        # Makes the GitHub run show red, and GitHub emails you.
        sys.exit(f"Post {post['id']} failed: {post['error']}")
    print(f"Post {post['id']} is live.")


if __name__ == "__main__":
    main()

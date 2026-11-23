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
import re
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


X_LIMIT = 280  # standard (non-Premium) X account


def x_len(text: str) -> int:
    return len(text) + sum(1 for ch in text if ord(ch) > 0xFFFF)  # emoji count as 2


def split_for_x(text: str, limit: int = X_LIMIT) -> list[str]:
    """Splits a long post into tweets of max 280 chars: at paragraph breaks first,
    then at sentence ends. Short posts stay one tweet."""
    if x_len(text) <= limit:
        return [text]
    pieces = []
    for para in text.split("\n\n"):
        if x_len(para) <= limit:
            pieces.append(para)
        else:  # a very long paragraph: split by sentences
            sentences = re.split(r"(?<=[.!?])\s+", para)
            buf = ""
            for snt in sentences:
                cand = f"{buf} {snt}".strip()
                if buf and x_len(cand) > limit:
                    pieces.append(buf)
                    buf = snt
                else:
                    buf = cand
            if buf:
                pieces.append(buf)
    tweets, buf = [], ""
    for piece in pieces:  # pack paragraphs back together while they fit
        cand = f"{buf}\n\n{piece}" if buf else piece
        if buf and x_len(cand) > limit:
            tweets.append(buf)
            buf = piece
        else:
            buf = cand
    if buf:
        tweets.append(buf)
    return tweets


DRIVE_URL = "https://drive.usercontent.google.com/download?id={}&export=download&confirm=t"


def download_video(drive_id: str, path: str = "/tmp/reel.mp4") -> str:
    """Downloads a reel from Google Drive (file must be shared by link)."""
    r = requests.get(DRIVE_URL.format(drive_id), stream=True, timeout=300)
    if r.status_code != 200 or "text/html" in r.headers.get("content-type", ""):
        raise RuntimeError(f"Drive download failed ({r.status_code}). Is the file shared by link?")
    with open(path, "wb") as f:
        for chunk in r.iter_content(1 << 20):
            f.write(chunk)
    return path


def x_upload_video(session, path: str) -> str:
    """Uploads a video to X in chunks and waits until X has processed it. Returns the media id."""
    api = "https://api.x.com/2/media/upload"
    size = os.path.getsize(path)
    r = session.post(f"{api}/initialize", json={
        "media_type": "video/mp4", "total_bytes": size, "media_category": "tweet_video"}, timeout=60)
    if not r.ok:
        raise RuntimeError(f"X video init said {r.status_code}: {r.text[:300]}")
    media_id = r.json()["data"]["id"]
    with open(path, "rb") as f:
        for i, chunk in enumerate(iter(lambda: f.read(4 << 20), b"")):
            r = session.post(f"{api}/{media_id}/append", data={"segment_index": i},
                             files={"media": chunk}, timeout=300)
            if not r.ok:
                raise RuntimeError(f"X video upload said {r.status_code}: {r.text[:300]}")
    r = session.post(f"{api}/{media_id}/finalize", timeout=60)
    if not r.ok:
        raise RuntimeError(f"X video finalize said {r.status_code}: {r.text[:300]}")
    info = r.json()["data"].get("processing_info")
    for _ in range(60):  # up to ~10 minutes
        if not info or info.get("state") == "succeeded":
            return media_id
        if info.get("state") == "failed":
            raise RuntimeError(f"X couldn't process the video: {info}")
        time.sleep(info.get("check_after_secs", 5))
        r = session.get(api, params={"command": "STATUS", "media_id": media_id}, timeout=60)
        info = r.json()["data"].get("processing_info")
    raise RuntimeError("X video processing took too long")


def post_to_x(text: str, video_path: str | None = None) -> str:
    """Posts to X. Over 280 chars: posts a short thread (each part replies to the previous).
    Returns the link to the first tweet."""
    session = OAuth1Session(
        os.environ["X_API_KEY"].strip(),
        client_secret=os.environ["X_API_SECRET"].strip(),
        resource_owner_key=os.environ["X_ACCESS_TOKEN"].strip(),
        resource_owner_secret=os.environ["X_ACCESS_TOKEN_SECRET"].strip(),
    )
    media_id = x_upload_video(session, video_path) if video_path else None
    first_id, reply_to = None, None
    for part in split_for_x(text):
        body = {"text": part}
        if media_id and not first_id:
            body["media"] = {"media_ids": [media_id]}
        if reply_to:
            body["reply"] = {"in_reply_to_tweet_id": reply_to}
        r = session.post("https://api.x.com/2/tweets", json=body, timeout=30)
        if r.status_code not in (200, 201):
            if first_id:  # first part is live, a later part failed: report but keep the link
                print(f"X thread part failed ({r.status_code}): {r.text[:200]}")
                break
            raise RuntimeError(f"X said {r.status_code}: {r.text[:300]}")
        reply_to = r.json()["data"]["id"]
        first_id = first_id or reply_to
    return f"https://x.com/i/web/status/{first_id}"


def post_to_threads(text: str, topic_tag: str | None, drive_id: str | None = None) -> tuple[str, str]:
    """Returns (link, post id). The id is used later to read the post's Insights."""
    token = os.environ["THREADS_ACCESS_TOKEN"]
    # Step 1: create the post (not visible yet). Threads fetches a video itself from a public link.
    data = {"media_type": "TEXT", "text": text, "access_token": token}
    if drive_id:
        data.update(media_type="VIDEO", video_url=DRIVE_URL.format(drive_id))
    if topic_tag:
        data["topic_tag"] = topic_tag  # Threads' topic label (not a hashtag in the text)
    r = requests.post(f"{THREADS_API}/me/threads", timeout=30, data=data)
    if r.status_code != 200:
        raise RuntimeError(f"Threads (create) said {r.status_code}: {r.text[:300]}")
    creation_id = r.json()["id"]
    time.sleep(5)  # Meta recommends a short wait before publishing.
    for _ in range(60 if drive_id else 0):  # a video needs processing first, up to ~10 minutes
        s = requests.get(f"{THREADS_API}/{creation_id}", timeout=30, params={
            "fields": "status,error_message", "access_token": token}).json()
        if s.get("status") == "FINISHED":
            break
        if s.get("status") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Threads couldn't process the video: {s.get('error_message')}")
        time.sleep(10)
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
    # X posts only at x_times (X costs money per post); Threads posts at every slot.
    x_slot = not slot or slot[-5:] in settings["posting"].get("x_times", settings["posting"]["times"])
    drive_id = post.get("drive_id")  # reels: always go to X too
    if "x" in platforms and (x_slot or drive_id) and not post.get("x_url"):
        try:
            # X cracked down on "comment KEYWORD" bait, so on X the free-video CTA asks for a DM.
            x_text = re.sub(r"(?i)\bcomment FRONT\b", "DM me FRONT", text)
            post["x_url"] = post_to_x(x_text, download_video(drive_id) if drive_id else None)
            print(f"X: {post['x_url']}")
        except KeyError as e:
            errors.append(f"X: missing GitHub secret {e}")
        except Exception as e:
            errors.append(f"X: {e}")
        save_queue(queue)
    if "threads" in platforms and not post.get("threads_url"):
        try:
            post["threads_url"], post["threads_id"] = post_to_threads(text, post.get("topic_tag") or settings.get("threads_topic_tag"), drive_id)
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

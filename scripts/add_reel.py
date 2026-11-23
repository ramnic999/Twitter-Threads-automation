"""Adds a reel (video on Google Drive) to the posting queue, one reel per day.

Usage: python add_reel.py <drive_file_id> <local_copy.mp4> "<caption>" <topic_tag>
The Drive file must be shared by link. The local copy is only used to check length and size.
"""

import json
import subprocess
import sys

from common import capitalize, load_queue, now_in, save_queue, text_problems

X_MAX_SECONDS = 140  # standard (non-Premium) X account
POSTS_PER_DAY = 5


def main():
    drive_id, local, caption, topic = sys.argv[1:5]
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "json", local],
        capture_output=True, text=True, check=True).stdout)["format"]
    seconds, mb = float(probe["duration"]), int(probe["size"]) / 1e6
    assert seconds <= X_MAX_SECONDS, f"{seconds:.0f}s is over X's {X_MAX_SECONDS}s limit"
    assert mb <= 500, f"{mb:.0f} MB is too big for X (512 MB)"
    caption = capitalize(caption)
    assert "\n" not in caption and len(caption) <= 120, "Caption must be one hook line, max 120 chars"
    assert not text_problems(caption), text_problems(caption)

    queue = load_queue()
    posts = queue["posts"]
    today = now_in("Europe/Warsaw").strftime("%Y-%m-%d")
    used = {p["id"] for p in posts}
    n = 1
    while f"reel-{today}-{n}" in used:
        n += 1
    reel = {"id": f"reel-{today}-{n}", "status": "approved", "text": caption, "format": "video",
            "drive_id": drive_id, "topic_tag": topic, "cta": "none", "story_id": "none",
            "created_at": today, "posted_at": None, "x_url": None, "threads_url": None,
            "threads_id": None, "metrics": None, "error": None, "warnings": []}

    # One reel per day: the k-th waiting reel goes after the (5k+1)-th waiting post.
    waiting = [p for p in posts if p.get("status") == "approved"]
    k = sum(1 for p in waiting if p.get("drive_id"))
    after = waiting[min(POSTS_PER_DAY * k + 1, len(waiting)) - 1] if waiting else None
    posts.insert(posts.index(after) + 1 if after else len(posts), reel)
    save_queue(queue)
    print(f"Added {reel['id']} ({seconds:.0f}s, {mb:.0f} MB), {POSTS_PER_DAY * k + 1} posts from now.")


if __name__ == "__main__":
    main()

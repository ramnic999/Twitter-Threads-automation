"""SCHEDULER: sleeps until the next posting time, then says "due".

GitHub's own timer often skips runs, so scheduler.yml runs this in a loop:
wait -> start post.yml -> start itself again. A job may run max 6 hours,
so waits longer than MAX_WAIT end with "wait" and the next run keeps waiting.
"""

import os
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from common import load_settings

MAX_WAIT = timedelta(hours=5, minutes=30)
DELAY = timedelta(minutes=6)  # post a few minutes after the slot


def next_slot(now, times):
    for day in (now.date(), now.date() + timedelta(days=1)):
        for t in sorted(times):
            h, m = map(int, t.split(":"))
            slot = datetime(day.year, day.month, day.day, h, m, tzinfo=now.tzinfo) + DELAY
            if slot > now:
                return slot


def main():
    posting = load_settings()["posting"]
    now = datetime.now(ZoneInfo(posting["timezone"]))
    slot = next_slot(now, posting["times"])
    wait = slot - now
    result = "due" if wait <= MAX_WAIT else "wait"
    print(f"Next slot {slot:%Y-%m-%d %H:%M %Z}; sleeping {min(wait, MAX_WAIT)}; result: {result}")
    time.sleep(min(wait, MAX_WAIT).total_seconds())
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
        f.write(f"result={result}\n")


if __name__ == "__main__":
    main()

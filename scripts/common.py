"""Shared helpers: file paths, settings, the queue, and DRY_RUN."""

import json
import os
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_FILE = ROOT / "config" / "settings.json"
QUEUE_FILE = ROOT / "queue" / "queue.json"
STATE_FILE = ROOT / "queue" / "state.json"
TRANSCRIPTS_DIR = ROOT / "inputs" / "transcripts"
USED_DIR = ROOT / "inputs" / "used"
RESEARCH_FILE = ROOT / "inputs" / "research.md"
BRAND_FILE = ROOT / "brand" / "brand.md"
PLAYBOOK_FILE = ROOT / "brand" / "playbook.md"
PROMPT_FILE = ROOT / "prompts" / "generate.md"

X_MAX = 280
THREADS_MAX = 500

# Loads keys from a local .env file when testing on your PC.
# On GitHub the keys come from Secrets instead, and this does nothing.
load_dotenv(ROOT / ".env")


def is_dry_run() -> bool:
    return os.getenv("DRY_RUN", "true").strip().lower() in ("1", "true", "yes")


def load_settings() -> dict:
    return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))


def load_queue() -> dict:
    if not QUEUE_FILE.exists():
        return {"posts": []}
    return json.loads(QUEUE_FILE.read_text(encoding="utf-8"))


def save_queue(queue: dict) -> None:
    QUEUE_FILE.write_text(
        json.dumps(queue, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def load_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def now_in(tz_name: str) -> datetime:
    return datetime.now(ZoneInfo(tz_name))


def strip_comments(text: str) -> str:
    """Removes the <!-- instructions --> from template files."""
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL).strip()


def text_problems(x: str, threads: str) -> list[str]:
    """Checks a post against the hard rules. Returns a list of problems."""
    problems = []
    if not x.strip():
        problems.append("X text is empty")
    if len(x) > X_MAX:
        problems.append(f"X text is {len(x)} chars (max {X_MAX})")
    if not threads.strip():
        problems.append("Threads text is empty")
    if len(threads) > THREADS_MAX:
        problems.append(f"Threads text is {len(threads)} chars (max {THREADS_MAX})")
    for name, text in (("X", x), ("Threads", threads)):
        if "—" in text or "–" in text:
            problems.append(f"{name} text has a long dash")
        if re.search(r"(^|\s)#\w", text):
            problems.append(f"{name} text has a hashtag")
    return problems

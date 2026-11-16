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
NICHE_FILE = ROOT / "brand" / "niche-research.md"
QUESTIONS_FILE = ROOT / "brand" / "questions.md"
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


def text_problems(text: str, max_chars: int = 450) -> list[str]:
    """Checks a post against the hard rules. Returns a list of problems.
    Length is counted the way X counts it (emoji = 2). Threads' own limit is 500."""
    problems = []
    length = len(text) + sum(1 for ch in text if ord(ch) > 0xFFFF)
    if not text.strip():
        problems.append("text is empty")
    if length > max_chars:
        problems.append(f"text is {length} chars (max {max_chars})")
    if "\u2014" in text or "\u2013" in text:
        problems.append("text has a long dash")
    if re.search(r"(^|\s)#\w", text):
        problems.append("text has a hashtag")
    return problems


def capitalize(text: str) -> str:
    """Every sentence starts with a capital letter, and "i" is always "I" (owner's rule)."""
    text = re.sub(r"\bi(?=('m|'d|'ve|'ll|\b))", "I", text)
    names = (r"january|february|march|april|may|june|july|august|september|october|november|december|"
             r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|poland|polish|instagram|threads|reddit|youtube")
    text = re.sub(rf"\b({names})\b", lambda m: m.group(1).capitalize(),
                  text, flags=re.IGNORECASE) if False else re.sub(
        rf"\b(?<!may )({names})\b", lambda m: m.group(1).capitalize() if m.group(1) != "may" else m.group(1), text)
    # first letter of the text, of each line, and after . ! ? followed by a space
    return re.sub(r"(^|[.!?]\s+|\n\s*)([a-z])", lambda m: m.group(1) + m.group(2).upper(), text)


def post_text(post: dict) -> str:
    """The text to publish. Older queue items had separate x/threads fields."""
    return post.get("text") or post.get("x", "")

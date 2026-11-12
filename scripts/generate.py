"""GENERATOR: turns transcripts into a week of X + Threads posts.

What it does, in order:
1. Reads brand.md, playbook.md, all .txt files in inputs/transcripts/
   (and research.md, only if there aren't enough transcripts).
2. Sends them to Claude with the instructions in prompts/generate.md.
3. Checks every post (length, dashes, hashtags, CTA count).
4. Adds the posts to queue/queue.json with status "pending".
5. Moves the used transcripts to inputs/used/.

DRY_RUN=true: steps 1-3 only. Prints the posts, changes no files.
"""

import json
import math
import os
import shutil
import sys

import anthropic

from common import (
    BRAND_FILE, PLAYBOOK_FILE, PROMPT_FILE, RESEARCH_FILE, TRANSCRIPTS_DIR,
    USED_DIR, is_dry_run, load_queue, load_settings, now_in, save_queue,
    strip_comments, text_problems,
)

# Each transcript gives roughly this many post ideas. If there are fewer
# transcripts than needed for the week, research.md is used to fill the gap.
IDEAS_PER_TRANSCRIPT = 5

POST_SCHEMA = {
    "type": "object",
    "properties": {
        "posts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "idea": {"type": "string"},
                    "format": {"type": "string", "enum": ["value", "myth", "story", "recently", "list", "idea", "proof"]},
                    "length": {"type": "string", "enum": ["short", "long"]},
                    "x": {"type": "string"},
                    "threads": {"type": "string"},
                    "source": {"type": "string", "enum": ["transcript", "research"]},
                    "source_file": {"type": "string"},
                    "source_quote": {"type": "string"},
                    "has_cta": {"type": "boolean"},
                },
                "required": ["idea", "format", "length", "x", "threads", "source",
                             "source_file", "source_quote", "has_cta"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["posts"],
    "additionalProperties": False,
}


def read_transcripts() -> list[tuple[str, str]]:
    files = sorted(
        p for p in TRANSCRIPTS_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in (".txt", ".md")
    )
    return [(p.name, p.read_text(encoding="utf-8").strip()) for p in files]


def read_research() -> str:
    if not RESEARCH_FILE.exists():
        return ""
    text = strip_comments(RESEARCH_FILE.read_text(encoding="utf-8"))
    # Ignore the template placeholder lines like "- [trending topic ...]".
    lines = [l for l in text.splitlines()
             if l.strip() and not l.lstrip("-* ").startswith("[") and not l.startswith("#")]
    return "\n".join(lines).strip()


def build_prompt(settings, transcripts, research, recent_ideas, num_posts) -> str:
    brand = strip_comments(BRAND_FILE.read_text(encoding="utf-8"))
    if PLAYBOOK_FILE.exists():
        playbook = strip_comments(PLAYBOOK_FILE.read_text(encoding="utf-8"))
        brand += "\n\n# PLAYBOOK (what works on X and Threads)\n" + playbook

    transcripts_text = "\n\n".join(
        f'<transcript file="{name}">\n{text}\n</transcript>' for name, text in transcripts
    ) or "(no transcripts this week)"

    if recent_ideas:
        research_note = "\n\nIdeas already used in recent weeks (don't repeat them):\n" + \
            "\n".join(f"- {i}" for i in recent_ideas)
    else:
        research_note = ""

    prompt = PROMPT_FILE.read_text(encoding="utf-8")
    return (prompt
            .replace("{{BRAND}}", brand or "(not filled in yet)")
            .replace("{{TRANSCRIPTS}}", transcripts_text)
            .replace("{{RESEARCH}}", (research or "(not needed this week)") + research_note)
            .replace("{{NUM_POSTS}}", str(num_posts))
            .replace("{{MAX_CTA}}", str(settings["max_cta_per_week"])))


def ask_claude(settings, prompt) -> list[dict]:
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    with client.beta.messages.stream(
        model=settings["claude_model"],
        max_tokens=64000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # if the main model declines, another one finishes the job
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": POST_SCHEMA},
        },
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        response = stream.get_final_message()

    if response.stop_reason == "refusal":
        sys.exit("Claude declined to write the posts. Check the transcripts and try again.")
    if response.stop_reason == "max_tokens":
        sys.exit("Claude's answer was cut off. Try again, or lower posts_per_week.")

    text = "".join(b.text for b in response.content if b.type == "text")
    u = response.usage
    print(f"Claude usage: {u.input_tokens} input tokens, {u.output_tokens} output tokens")
    return json.loads(text)["posts"]


def main():
    settings = load_settings()
    dry_run = is_dry_run()
    transcripts = read_transcripts()
    needed = settings["posts_per_week"]
    if os.getenv("MAX_POSTS", "").strip():  # set by the "how many posts" box on GitHub
        needed = int(os.environ["MAX_POSTS"])

    research = ""
    if len(transcripts) * IDEAS_PER_TRANSCRIPT < needed:
        research = read_research()
        if research:
            print("Not enough transcripts, so research.md is used as a fallback.")

    if not transcripts and not research:
        sys.exit("Nothing to write from: inputs/transcripts/ is empty and research.md has no topics.")

    # Don't stretch a little material into 21 near-identical posts.
    num_posts = needed
    if not research:
        num_posts = min(needed, len(transcripts) * 6)
        if num_posts < needed:
            print(f"Only enough material for up to {num_posts} posts this week "
                  f"(add more transcripts or topics in research.md for {needed}).")

    print(f"Transcripts: {[n for n, _ in transcripts] or 'none'}")
    queue = load_queue()
    recent_ideas = [p["idea"] for p in queue["posts"][-42:]]
    posts = ask_claude(settings, build_prompt(settings, transcripts, research, recent_ideas, num_posts))

    # Check every post and note problems so you see them while reviewing.
    cta_count = 0
    today = now_in(settings["generator"]["timezone"]).strftime("%Y-%m-%d")
    new_items = []
    for i, p in enumerate(posts, start=1):
        warnings = text_problems(p["x"], p["threads"])
        if p["has_cta"]:
            cta_count += 1
            if cta_count > settings["max_cta_per_week"]:
                warnings.append("too many CTA posts this week")
        if p["source"] == "research":
            warnings.append("made from research, not your own words: double-check facts")
        new_items.append({
            "id": f"{today}-{i:02d}",
            "status": "pending",
            "x": p["x"],
            "threads": p["threads"],
            "idea": p["idea"],
            "format": p["format"],
            "length": p["length"],
            "has_cta": p["has_cta"],
            "source": p["source"],
            "source_file": p["source_file"],
            "source_quote": p["source_quote"],
            "warnings": warnings,
            "created_at": today,
            "posted_at": None,
            "x_url": None,
            "threads_url": None,
            "error": None,
        })

    report = format_report(new_items, dry_run)
    print(report)
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(report)

    if dry_run:
        print("\nDRY_RUN: nothing was saved and no transcripts were moved.")
        return

    queue["posts"].extend(new_items)
    save_queue(queue)
    USED_DIR.mkdir(parents=True, exist_ok=True)
    for name, _ in transcripts:
        shutil.move(str(TRANSCRIPTS_DIR / name), str(USED_DIR / name))
    print(f"\nSaved {len(new_items)} pending posts to queue/queue.json "
          f"and moved {len(transcripts)} transcript(s) to inputs/used/.")


def format_report(items, dry_run) -> str:
    lines = [f"## {'DRY RUN: ' if dry_run else ''}{len(items)} new posts\n"]
    for it in items:
        lines.append(f"### {it['id']} ({it['format']}, {it['length']}, from {it['source_file']})")
        lines.append(f"**X ({len(it['x'])} chars):**\n```\n{it['x']}\n```")
        lines.append(f"**Threads ({len(it['threads'])} chars):**\n```\n{it['threads']}\n```")
        if it["warnings"]:
            lines.append("Warnings: " + "; ".join(it["warnings"]))
        lines.append("")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()

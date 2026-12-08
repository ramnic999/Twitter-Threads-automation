"""GENERATOR: writes a week of X + Threads posts.

What it does, in order:
1. Reads the story bank (brand.md), playbook, niche research, real audience questions,
   new reel transcripts, this week's trends, recent posts and their performance.
2. Asks Claude for the week's posts (prompts/generate.md).
3. AI-tell check on every post (scripts/lint.py). Posts that sound like AI get ONE rewrite pass.
4. Duplicate guard: drops posts too similar to the last 60 posts or to each other.
5. Checks length, CTA counts and story cooldown, orders the week, saves to queue/queue.json.
6. Moves the used transcripts to inputs/used/.

DRY_RUN=true: steps 1-5 only. Prints the posts, changes no files.
"""

import json
import os
import shutil
import sys
from datetime import date, timedelta

import anthropic

from common import (
    AUDIENCE_FILE, BRAND_FILE, NICHE_FILE, PLAYBOOK_FILE, PROMPT_FILE, QUESTIONS_FILE, RESEARCH_FILE,
    TRANSCRIPTS_DIR, USED_DIR, capitalize, is_dry_run, load_queue, load_settings, now_in, post_text,
    save_queue, strip_comments, text_problems,
)
from lint import lint, most_similar, similarity

FORMATS = ["belief", "technical", "attention", "story", "insight", "conviction", "proof", "question", "answer", "list", "myth", "analogy", "then_vs_now", "connect"]
TOPIC_TAGS = ["Calisthenics", "Mindset", "Health", "Fitness", "Front Lever"]
POST_SCHEMA = {
    "type": "object",
    "properties": {
        "posts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "idea": {"type": "string"},
                    "format": {"type": "string", "enum": FORMATS},
                    "pillar": {"type": "string", "enum": ["personal", "expertise", "proof", "trend", "opinion"]},
                    "hook_type": {"type": "string"},
                    "story_id": {"type": "string"},
                    "cta": {"type": "string", "enum": ["none", "lead_magnet", "offer"]},
                    "experiment": {"type": "boolean"},
                    "text": {"type": "string"},
                    "source": {"type": "string", "enum": ["transcript", "research", "brand"]},
                    "source_file": {"type": "string"},
                    "source_quote": {"type": "string"},
                    "topic_tag": {"type": "string", "enum": TOPIC_TAGS},
                },
                "required": ["idea", "format", "pillar", "hook_type", "story_id", "cta", "experiment",
                             "text", "source", "source_file", "source_quote", "topic_tag"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["posts"],
    "additionalProperties": False,
}
REWRITE_SCHEMA = {
    "type": "object",
    "properties": {"rewrites": {"type": "array", "items": {
        "type": "object",
        "properties": {"index": {"type": "integer"}, "text": {"type": "string"}},
        "required": ["index", "text"], "additionalProperties": False}}},
    "required": ["rewrites"], "additionalProperties": False,
}
DUPLICATE_LIMIT = 0.6     # similarity at or above this = too close to an earlier post
STORY_COOLDOWN_DAYS = 10


def read_file(path) -> str:
    return strip_comments(path.read_text(encoding="utf-8")) if path.exists() else ""


def read_transcripts() -> list[tuple[str, str]]:
    files = sorted(p for p in TRANSCRIPTS_DIR.iterdir()
                   if p.is_file() and p.suffix.lower() in (".txt", ".md"))
    return [(p.name, p.read_text(encoding="utf-8").strip()) for p in files]


def read_research() -> str:
    lines = [l for l in read_file(RESEARCH_FILE).splitlines()
             if l.strip() and not l.lstrip("-* ").startswith("[") and not l.startswith("#")]
    return "\n".join(lines).strip()


def length_bucket(text: str) -> str:
    n = len(text)
    return "short" if n < 150 else ("medium" if n <= 280 else "long")


def engagement(m: dict) -> float:
    """Simple score: replies count most (strongest signal on both platforms)."""
    return (m.get("likes", 0) + 3 * m.get("replies", 0) + 2 * (m.get("reposts", 0) + m.get("quotes", 0))
            + m.get("bookmarks", 0) + m.get("views", 0) / 100)


def platform_block(posts: list[dict], key: str, name: str) -> str:
    measured = [p for p in posts if p.get("status") == "posted" and p.get(key)][-60:]
    if len(measured) < 6:
        return f"{name}: not enough data yet ({len(measured)} posts measured)."
    ranked = sorted(measured, key=lambda p: engagement(p[key]), reverse=True)

    def line(p):
        m = p[key]
        return (f"- [{p.get('format')}/{p.get('hook_type')}/{p.get('pillar')}/{length_bucket(post_text(p))}/"
                f"story:{p.get('story_id')}] views {m.get('views', 0)}, likes {m.get('likes', 0)}, "
                f"replies {m.get('replies', 0)}, reposts {m.get('reposts', 0)}: \"{post_text(p)[:160]}\"")
    return (f"{name} TOP 5 (do more of WHY these worked):\n" + "\n".join(line(p) for p in ranked[:5]) +
            f"\n{name} BOTTOM 5 (avoid what these have in common):\n" + "\n".join(line(p) for p in ranked[-5:]))


def performance_block(posts: list[dict]) -> str:
    """Results per platform. The same text goes to both, so prefer formats that win on BOTH,
    and note where the platforms disagree."""
    return (platform_block(posts, "metrics", "THREADS") + "\n\n" + platform_block(posts, "x_metrics", "X") +
            "\n\nWhen choosing formats, prefer what works on both platforms. If they disagree, "
            "lean toward Threads (where most of the views are now), but keep 1-2 posts aimed at what wins on X.")


def recent_block(posts: list[dict]) -> str:
    recent = [p for p in posts if p.get("status") in ("posted", "approved")][-30:]
    if not recent:
        return "(nothing yet)"
    return "\n".join(f"- {p.get('posted_at') or p.get('created_at')} [story:{p.get('story_id', 'none')}] "
                     f"\"{post_text(p)[:140]}\"" for p in recent)


def build_prompt(settings, transcripts, research, queue_posts, num_posts) -> str:
    brand = read_file(BRAND_FILE)
    playbook = read_file(PLAYBOOK_FILE)
    if playbook:
        brand += "\n\n# PLAYBOOK (what works on X and Threads)\n" + playbook
    transcripts_text = "\n\n".join(
        f'<transcript file="{name}">\n{text}\n</transcript>' for name, text in transcripts
    ) or "(no new reels this week: use the brand story bank and the niche research)"
    cta = settings["cta_per_week"]
    scale = num_posts / settings["posts_per_week"]
    lead, offer = round(cta["lead_magnet"] * scale), round(cta["offer"] * scale)
    return (PROMPT_FILE.read_text(encoding="utf-8")
            .replace("{{BRAND}}", brand)
            .replace("{{AUDIENCE}}", read_file(AUDIENCE_FILE) or "(none)")
            .replace("{{NICHE}}", read_file(NICHE_FILE) or "(none)")
            .replace("{{QUESTIONS}}", read_file(QUESTIONS_FILE) or "(none yet)")
            .replace("{{PERFORMANCE}}", performance_block(queue_posts))
            .replace("{{TRANSCRIPTS}}", transcripts_text)
            .replace("{{RESEARCH}}", research or "(nothing special this week)")
            .replace("{{RECENT}}", recent_block(queue_posts))
            .replace("{{NUM_POSTS}}", str(num_posts))
            .replace("{{LEAD_CTAS}}", str(lead))
            .replace("{{OFFER_CTAS}}", str(offer)))


def call_claude(settings, prompt, schema, effort="high") -> dict:
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    with client.beta.messages.stream(
        model=settings["claude_model"],
        max_tokens=64000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # if the main model declines, another one finishes the job
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        response = stream.get_final_message()
    if response.stop_reason == "refusal":
        sys.exit("Claude declined to write the posts. Try again.")
    if response.stop_reason == "max_tokens":
        sys.exit("Claude's answer was cut off. Try again, or lower posts_per_week.")
    u = response.usage
    print(f"Claude usage: {u.input_tokens} input tokens, {u.output_tokens} output tokens")
    return json.loads("".join(b.text for b in response.content if b.type == "text"))


def rewrite_pass(settings, posts: list[dict], max_chars: int) -> None:
    """Sends posts that sound like AI back to Claude once, with the exact problems found."""
    todo = [(i, p, lint(p["text"])) for i, p in enumerate(posts)]
    todo = [(i, p, r) for i, p, r in todo if r["verdict"] == "rewrite" or text_problems(p["text"], max_chars)]
    if not todo:
        return
    print(f"Rewriting {len(todo)} post(s) that failed the AI-tell or length check.")
    rules = PROMPT_FILE.read_text(encoding="utf-8")
    rules = rules[rules.index("# HOOK"):rules.index("# OUTPUT FORMAT")]
    items = "\n\n".join(
        f"<post index=\"{i}\">\n{p['text']}\n</post>\nProblems: {'; '.join(r['issues'] + text_problems(p['text'], max_chars))}"
        for i, p, r in todo)
    prompt = (f"These posts by @mikeycalis break the writing rules below. Rewrite each one so it keeps the same idea, "
              f"facts, hook strength and his casual voice (with proper capitalization), but fixes every listed problem. Use full, natural "
              f"sentences. Do not add new facts. Do not add confessions, hedges or new fragments. Keep any CTA line.\n\n"
              f"{rules}\n\n{items}\n\nReturn JSON: {{\"rewrites\": [{{\"index\": <index>, \"text\": \"...\"}}]}}")
    result = call_claude(settings, prompt, REWRITE_SCHEMA, effort="medium")
    for r in result["rewrites"]:
        if 0 <= r["index"] < len(posts):
            posts[r["index"]]["text"] = r["text"]
            posts[r["index"]]["rewritten"] = True


def order_week(items: list[dict]) -> list[dict]:
    """Spreads CTA posts through the week (about every other day) and avoids two stories in a row."""
    ctas = [p for p in items if p["cta"] != "none"]
    rest = [p for p in items if p["cta"] == "none"]
    # no two story posts back to back
    ordered = []
    while rest:
        nxt = next((p for p in rest if not (ordered and ordered[-1]["format"] == "story" and p["format"] == "story")), rest[0])
        rest.remove(nxt)
        ordered.append(nxt)
    # CTA posts at roughly days 2, 4 and 6 (offer last), each after a non-CTA post
    ctas.sort(key=lambda p: p["cta"] == "offer")
    slots = [4, 10, 16, 19, 7, 13]
    for p, pos in zip(ctas, slots):
        ordered.insert(min(pos, len(ordered)), p)
    for p in ctas[len(slots):]:
        ordered.append(p)
    return ordered


def main():
    settings = load_settings()
    dry_run = is_dry_run()
    max_chars = settings.get("max_chars", 450)
    transcripts = read_transcripts()
    num_posts = int(os.getenv("MAX_POSTS", "").strip() or settings["posts_per_week"])
    queue = load_queue()
    # The automatic Monday run only writes a new week if none was written in the last 5 days.
    week_ago = str(now_in(settings["generator"]["timezone"]).date() - timedelta(days=5))
    if os.getenv("SCHEDULED") == "true" and any(
            p.get("created_at", "") >= week_ago and p.get("idea") for p in queue["posts"]):
        print("This week's posts were already written. Nothing to do.")
        return
    history = queue["posts"]

    print(f"Transcripts: {[n for n, _ in transcripts] or 'none'}")
    prompt = build_prompt(settings, transcripts, read_research(), history, num_posts)
    posts = call_claude(settings, prompt, POST_SCHEMA)["posts"]

    # 1. AI-tell / length check, one rewrite pass for the failures
    rewrite_pass(settings, posts, max_chars)

    for p in posts:
        p["text"] = capitalize(p["text"])

    # 2. Duplicate guard against the last 60 posts and within this batch
    earlier = [post_text(p) for p in history[-60:]]
    kept = []
    for p in posts:
        score = most_similar(p["text"], earlier + [k["text"] for k in kept])
        if score >= DUPLICATE_LIMIT:
            print(f"Dropped (too similar to an earlier post, {score:.2f}): {p['text'][:80]}")
            continue
        kept.append(p)

    # 3. Story cooldown: the same story angle at most once per 10 days
    today_d = now_in(settings["generator"]["timezone"]).date()
    recent_stories = {p.get("story_id") for p in history
                      if p.get("story_id") not in (None, "none") and p.get("format") == "story"
                      and p.get("created_at", "") >= str(today_d - timedelta(days=STORY_COOLDOWN_DAYS))}

    today = str(today_d)
    used_ids = {p.get("id") for p in history}
    next_n = 1
    items, seen_stories = [], set()
    for p in order_week(kept):
        warnings = text_problems(p["text"], max_chars)
        lint_result = lint(p["text"])
        if lint_result["verdict"] == "rewrite":
            warnings.append("still sounds like AI: " + "; ".join(lint_result["issues"]))
        sid = p["story_id"]
        # Only full story posts use up a story angle; a short post citing one fact doesn't.
        if p["format"] == "story" and sid != "none" and (sid in recent_stories or sid in seen_stories):
            warnings.append(f"story '{sid}' used in the last {STORY_COOLDOWN_DAYS} days")
        if p["format"] == "story":
            seen_stories.add(sid)
        hard_problem = any(k in " ".join(warnings) for k in ("chars", "empty", "dash", "hashtag", "sounds like AI", "story '"))
        status = "approved" if settings.get("auto_approve") and not hard_problem else "pending"
        while f"{today}-{next_n:02d}" in used_ids:
            next_n += 1
        used_ids.add(f"{today}-{next_n:02d}")
        items.append({
            "id": f"{today}-{next_n:02d}",
            "status": status,
            "text": p["text"],
            "idea": p["idea"],
            "format": p["format"],
            "pillar": p["pillar"],
            "hook_type": p["hook_type"],
            "story_id": sid,
            "cta": p["cta"],
            "experiment": p["experiment"],
            "length": length_bucket(p["text"]),
            "rewritten": p.get("rewritten", False),
            "source": p["source"],
            "source_file": p["source_file"],
            "source_quote": p["source_quote"],
            "topic_tag": p["topic_tag"],
            "warnings": warnings,
            "created_at": today,
            "posted_at": None,
            "x_url": None,
            "threads_url": None,
            "threads_id": None,
            "metrics": None,
            "error": None,
        })

    ctas = {c: sum(1 for i in items if i["cta"] == c) for c in ("lead_magnet", "offer")}
    print("Lengths:", {b: sum(1 for i in items if i["length"] == b) for b in ("short", "medium", "long")})
    report = format_report(items, dry_run, ctas)
    print(report)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(report)

    if dry_run:
        print("\nDRY_RUN: nothing was saved and no transcripts were moved.")
        return
    history.extend(items)
    save_queue(queue)
    USED_DIR.mkdir(parents=True, exist_ok=True)
    for name, _ in transcripts:
        shutil.move(str(TRANSCRIPTS_DIR / name), str(USED_DIR / name))
    print(f"\nSaved {len(items)} posts and moved {len(transcripts)} transcript(s) to inputs/used/.")


def format_report(items, dry_run, ctas) -> str:
    lines = [f"## {'DRY RUN: ' if dry_run else ''}{len(items)} new posts "
             f"(lead magnet CTAs: {ctas['lead_magnet']}, offer CTAs: {ctas['offer']})\n"]
    for it in items:
        tag = f"{it['format']}/{it['hook_type']}/{it['pillar']}/{it['length']}, story: {it['story_id']}, cta: {it['cta']}"
        extra = (", rewritten" if it["rewritten"] else "") + (", EXPERIMENT" if it["experiment"] else "")
        lines.append(f"### {it['id']} [{it['status']}] ({tag}, {len(it['text'])} chars{extra})")
        lines.append(f"```\n{it['text']}\n```")
        if it["warnings"]:
            lines.append("Warnings: " + "; ".join(it["warnings"]))
        lines.append("")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()

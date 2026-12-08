"""AI-TELL CHECK + DUPLICATE GUARD.

Finds the patterns that make a post read like AI (ported from the x-skills humanizer
scrub rules, V3) and measures how similar a post is to earlier posts.

verdict:
  "rewrite" -> 1 reveal bridge / negative parallelism / sincerity marker / staccato stack,
               or 3+ other markers. The generator sends it back to Claude for a rewrite.
  "flag"    -> 2 ordinary markers (allowed, just noted)
  "ok"      -> 0-1 ordinary markers
"""

import re

# Single hit = rewrite
REVEAL_BRIDGES = [
    r"(?im)^the (result|outcome|answer|lesson|catch|kicker|truth)\?",
    r"(?im)^here'?s (the thing|what|how|why)\b",
    r"(?i)\bstop \w[^,.\n]{0,40}[.,] start\b",
    r"(?im)^(plot twist|spoiler|the twist)[:?]",
    r"(?i)\bwhy\? because\b",
    r"(?i)\blet that sink in\b",
]
NEGATIVE_PARALLELISM = [
    r"(?i)\bit'?s not (just |about )?\w[^.\n]{0,50}[,.;] it'?s\b",
    r"(?i)\bisn'?t (the problem|the issue|about)\b[^.\n]{0,60}[.,;] \w+[^.\n]{0,40}\b(is|it'?s)\b",
    r"(?i)\bthis isn'?t about\b",
    r"(?i)\b(the )?(problem|issue|question) isn'?t\b[^.\n]{0,60}[,.;] (it'?s|the)\b",
    r"(?i)\bnot because\b[^.\n]{0,60}\. because\b",
]
SINCERITY = [
    r"(?im)^(let me be (honest|real|direct)|i'?ll be (honest|real)|honestly\?|real talk|not gonna lie|ngl|unpopular opinion)\b",
    r"(?i)\b(i might be wrong,? but|in my humble opinion)\b",
]
STACCATO = [
    r"(?im)^[a-z']+\.$",                                  # one-word line: "Still."
    r"(?im)^(\w+\. ){2,}\w+\.$",                           # "short. punchy. done."
    r"(?i)\bno \w+\. no \w+\. (just|only) \w+",           # "no x. no y. just z."
    r"(?i)\ball (of )?the \w+\. none of the \w+",
    r"(?i)\bsame \w+\. different \w+\b",                  # "same muscles. different job."
    r"(?i)\b(that'?s it|that'?s all|full stop)\.\s*$",
]
DEAD_CLOSERS = [
    r"(?i)(what do you think|thoughts|agree)\?\s*$",
    r"(?i)tag someone who needs this",
    r"(?i)let me know in the (replies|comments)\.?\s*$",
]
# Counted markers (3+ in a post = rewrite)
VOCAB = r"(?i)\b(significant(ly)?|crucial|notably|comprehensive|insights?|robust|leverage|foster|landscape|nuanced|streamline|elevate|empower|utili[sz]e|unlock|navigate|seamless(ly)?|ecosystem|quietly|journey|game[- ]changer|level up|deep dive|fundamentally|essentially|ultimately|particularly|load-bearing)\b"
TRIAD = r"(?i)\b(\w+), (\w+),? and (\w+)\b"


def x_len(text: str) -> int:
    """Characters as X counts them: emoji and other symbols beyond U+FFFF count as 2."""
    return len(text) + sum(1 for ch in text if ord(ch) > 0xFFFF)


def fragments(text: str) -> int:
    """Standalone sentences under 4 words (e.g. 'lock your arms.')."""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    return sum(1 for s in sentences if 0 < len(s.split()) < 4 and not s.strip().endswith("?"))


def lint(text: str) -> dict:
    hard, soft = [], []
    for name, patterns in (("reveal bridge", REVEAL_BRIDGES), ("negative parallelism", NEGATIVE_PARALLELISM),
                           ("sincerity marker", SINCERITY), ("staccato", STACCATO), ("dead closer", DEAD_CLOSERS)):
        for p in patterns:
            m = re.search(p, text)
            if m:
                hard.append(f"{name}: \"{m.group(0).strip()[:50]}\"")
    for m in re.finditer(VOCAB, text):
        soft.append(f"AI word: \"{m.group(0)}\"")
    triads = re.findall(TRIAD, text)
    if len(triads) > 1:
        soft.append(f"{len(triads)} lists of three")
    frags = fragments(text)
    if frags > 1:
        hard.append(f"{frags} short fragments (max 1)")
    verdict = "rewrite" if hard or len(soft) >= 3 else ("flag" if len(soft) == 2 else "ok")
    return {"verdict": verdict, "issues": hard + soft}


# ---------- duplicate guard ----------
def _trigrams(text: str) -> set:
    t = re.sub(r"\s+", " ", text.lower())
    return {t[i:i + 3] for i in range(max(0, len(t) - 2))}


def _tokens(text: str) -> set:
    return set(re.findall(r"[a-z0-9']+", text.lower()))


def strip_cta(text: str) -> str:
    """Removes the standard CTA lines so CTA posts aren't flagged as duplicates of each other."""
    keep = [l for l in text.splitlines()
            if not re.search(r"(?i)\b(comment|dm me)\s+(front|coaching)\b", l)]
    return "\n".join(keep)


def similarity(a: str, b: str) -> float:
    """Hybrid of character-trigram and word Jaccard (like last30days dedupe). 0..1"""
    def jac(x, y):
        return len(x & y) / len(x | y) if x and y else 0.0
    a, b = strip_cta(a), strip_cta(b)
    return max(jac(_trigrams(a), _trigrams(b)), jac(_tokens(a), _tokens(b)))


def most_similar(text: str, others: list[str]) -> float:
    return max((similarity(text, o) for o in others), default=0.0)

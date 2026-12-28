# Notes for Claude: @mikeycalis X + Threads automation

The owner is not a programmer. Explain things simply, step by step, and stop when they need to do something themselves.

## Weekly routine
Nov 26 2026: owner said skip reels. Nothing for him to send; the Monday generator runs on research + results alone.
Steps 1-4 below only apply if he sends reels again.

## Reel steps (only if the owner sends a Google Drive link with reels)
1. Open the Drive folder/files with the Google Drive tools. Skip any file already listed in `inputs/processed_drive_files.json`.
2. Download each reel (too big for the Drive tool) with
   `curl -L -o reel.mp4 "https://drive.usercontent.google.com/download?id=<FILE_ID>&export=download&confirm=t"`
   (works when the file is shared by link). Transcribe with faster-whisper `small.en`, feeding raw audio
   from ffmpeg as a float32 numpy array (passing the file path breaks on the installed PyAV).
   Fix obvious mishearings (e.g. "tug" -> "tuck"). Hosts needed are already allowed in the environment.
3. Save each transcript to `inputs/transcripts/<YYYY-MM-DD>-<reel name>.txt`, record the Drive file id in
   `inputs/processed_drive_files.json`, commit and push.
4. Post the reels themselves: for each reel write ONE line in his voice: a hook that says why to watch the video
   (e.g. "Why straddle front lever is easy and full is really hard 👇"), under 120 chars, no CTA. Then run
   `cd scripts && python add_reel.py <FILE_ID> <local.mp4> "<caption>" "<Calisthenics|Mindset|Health|Front Lever>"`.
   It queues one reel per day; post.py posts it as a video to Threads AND X (reels always go to X). Max 140 s (no X Premium).
   The Drive file must stay shared by link until it's posted. Commit and push queue.json.
5. "Generate posts" runs by itself every Monday (12:17 and 15:17 UTC; skips if posts were written in the last 5 days).
   Process reels before that if possible. If it already ran without them, the new transcripts feed next week.

6. (Only if he gets X Premium again) X Analytics CSV export can be imported for free:
   `cd scripts && python import_x_analytics.py <file.csv>`, then commit/push queue.json. This is how X results
   are learned for free (the API route costs ~$0.005 per post read).

7. Replies (Phase 3): when the owner sends screenshots/texts of other people's posts, write ONE ready reply per post
   in his voice, following `brand/reply-kit.md` (2-4 sentences, specific, his real facts, no pitching, capitalized).
   Automatic discovery of other accounts' posts isn't possible for free (Threads needs Meta App Review).

## How the system works
- Dec 28 2026: X posting is OFF (owner's choice: 97 posts, median 4 views). `platforms` = threads only. X code stays; add "x" back to turn it on.
- `scripts/generate.py`: story bank + niche research + real questions + results of recent posts + transcripts -> Claude ->
  21 posts (2 lead-magnet "comment FRONT" + 1 direct-offer "DM me FRONT" per week) -> AI-tell check (`scripts/lint.py`)
  with one rewrite pass -> duplicate guard (last 60 posts) + 10-day story cooldown -> `queue/queue.json`.
- `scripts/metrics.py` (daily): Threads Insights per post -> `metrics` (free). Also adds the owner's hand-written Threads posts
  to the queue as `manual-<id>` (status posted) so the generator learns from them. X results: read once per post via the API 2 days after posting
  (~$0.005 each), capped at 180 reads/month (~$0.90; owner's limit is $1/month). The generator learns top 5 / bottom 5 SEPARATELY per platform.
- Same text on X and Threads, max 450 chars. Owner has NO X Premium: posts over 280 chars go to X as a short
  thread (split at paragraph breaks in `scripts/post.py`); Threads gets one post. Research = Threads/IG/Reddit only (owner: X niche too small).
- Owner wants everything FREE (no paid APIs beyond what exists). No automatic replies under posts. On X, "comment FRONT" is swapped to "DM me FRONT" at posting time (X punishes comment-keyword bait).
- `brand/audience.md` (Dec 2026 belief-shift system): who we talk to (Mikey in 2024), the core loop, hook rules, CTAs (all end with comment FRONT; FRONT sends the 80-sec video + story video), why posts get views. Overrides older mix rules.
- `brand/brand.md` is the confirmed story bank (owner said nothing is off-limits). `brand/questions.md` = real audience questions.
- `scripts/post.py`: posts the next "approved" post at the times in `config/settings.json` (US Eastern): 5 a day on Threads, X only at `x_times` (3 a day). Reels (`drive_id`) go to both as video. `scheduler.yml` (GitHub loop: wait for slot -> run post.yml -> restart itself) triggers post.yml; post.yml's own cron is a backup. This ONLY works because the repo is PUBLIC (Dec 1 2026, owner's choice): public repos get unlimited free minutes. If the repo goes private again, disable scheduler.yml at once: it burns all 2,000 private minutes in ~2 days. GitHub's own cron is very unreliable on this account. The old Claude scheduled task is disabled (it burned Claude usage and got blocked).
- `auto_approve` is on (owner's choice): generated posts are "approved" straight away and published without review,
  except posts breaking a hard rule (length, dash, hashtag), which stay "pending". The owner checks posts after they go live.
- `brand/brand.md` (voice, story), `brand/playbook.md` (tips that work on X/Threads) and `brand/niche-research.md`
  (pain points, topic bank, hook templates, weekly mix) are read by the generator. Topics/hooks come from the research;
  reels give voice, story and cues. When the owner sends channels/videos/info, add findings to niche-research.md "Updates".
  When the owner pastes useful info or videos, summarize it into short bullets in `brand/playbook.md`.
- Never put API keys in files; they are GitHub Secrets.

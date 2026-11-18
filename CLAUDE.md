# Notes for Claude: @mikeycalis X + Threads automation

The owner is not a programmer. Explain things simply, step by step, and stop when they need to do something themselves.

## Weekly routine (owner sends a Google Drive link with new reels, usually Monday)
1. Open the Drive folder/files with the Google Drive tools. Skip any file already listed in `inputs/processed_drive_files.json`.
2. Download each reel (too big for the Drive tool) with
   `curl -L -o reel.mp4 "https://drive.usercontent.google.com/download?id=<FILE_ID>&export=download&confirm=t"`
   (works when the file is shared by link). Transcribe with faster-whisper `small.en`, feeding raw audio
   from ffmpeg as a float32 numpy array (passing the file path breaks on the installed PyAV).
   Fix obvious mishearings (e.g. "tug" -> "tuck"). Hosts needed are already allowed in the environment.
3. Save each transcript to `inputs/transcripts/<YYYY-MM-DD>-<reel name>.txt`, record the Drive file id in
   `inputs/processed_drive_files.json`, commit and push.
4. Run the "Generate posts" workflow (dry_run=false) on GitHub, then tell the owner the posts are ready to review.

5. (Only if he gets X Premium again) X Analytics CSV export can be imported for free:
   `cd scripts && python import_x_analytics.py <file.csv>`, then commit/push queue.json. This is how X results
   are learned for free (the API route costs ~$0.005 per post read).

6. Replies (Phase 3): when the owner sends screenshots/texts of other people's posts, write ONE ready reply per post
   in his voice, following `brand/reply-kit.md` (2-4 sentences, specific, his real facts, no pitching, capitalized).
   Automatic discovery of other accounts' posts isn't possible for free (Threads needs Meta App Review).

## How the system works
- `scripts/generate.py`: story bank + niche research + real questions + results of recent posts + transcripts -> Claude ->
  21 posts (2 lead-magnet "comment FRONT" + 1 direct-offer "DM me FRONT" per week) -> AI-tell check (`scripts/lint.py`)
  with one rewrite pass -> duplicate guard (last 60 posts) + 10-day story cooldown -> `queue/queue.json`.
- `scripts/metrics.py` (daily): Threads Insights per post -> `metrics` (free). X results: read once per post via the API 2 days after posting
  (~$0.005 each), capped at 180 reads/month (~$0.90; owner's limit is $1/month). The generator learns top 5 / bottom 5 SEPARATELY per platform.
- Same text on X and Threads, max 450 chars. Owner has NO X Premium: posts over 280 chars go to X as a short
  thread (split at paragraph breaks in `scripts/post.py`); Threads gets one post. Research = Threads/IG/Reddit only (owner: X niche too small).
- Owner wants everything FREE (no paid APIs beyond what exists). No automatic replies under posts.
- `brand/brand.md` is the confirmed story bank (owner said nothing is off-limits). `brand/questions.md` = real audience questions.
- `scripts/post.py`: hourly; posts the next "approved" post at the times in `config/settings.json` (US Eastern time); the same text goes to X and Threads.
- `auto_approve` is on (owner's choice): generated posts are "approved" straight away and published without review,
  except posts breaking a hard rule (length, dash, hashtag), which stay "pending". The owner checks posts after they go live.
- `brand/brand.md` (voice, story), `brand/playbook.md` (tips that work on X/Threads) and `brand/niche-research.md`
  (pain points, topic bank, hook templates, weekly mix) are read by the generator. Topics/hooks come from the research;
  reels give voice, story and cues. When the owner sends channels/videos/info, add findings to niche-research.md "Updates".
  When the owner pastes useful info or videos, summarize it into short bullets in `brand/playbook.md`.
- Never put API keys in files; they are GitHub Secrets.

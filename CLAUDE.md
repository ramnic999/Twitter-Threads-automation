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

## How the system works
- `scripts/generate.py`: transcripts -> Claude -> up to 21 posts in `queue/queue.json`, transcripts moved to `inputs/used/`.
- `scripts/post.py`: hourly; posts the next "approved" post at the times in `config/settings.json` (US Eastern time); the same text goes to X and Threads.
- `auto_approve` is on (owner's choice): generated posts are "approved" straight away and published without review,
  except posts breaking a hard rule (length, dash, hashtag), which stay "pending". The owner checks posts after they go live.
- `brand/brand.md` (voice, story), `brand/playbook.md` (tips that work on X/Threads) and `brand/niche-research.md`
  (pain points, topic bank, hook templates, weekly mix) are read by the generator. Topics/hooks come from the research;
  reels give voice, story and cues. When the owner sends channels/videos/info, add findings to niche-research.md "Updates".
  When the owner pastes useful info or videos, summarize it into short bullets in `brand/playbook.md`.
- Never put API keys in files; they are GitHub Secrets.

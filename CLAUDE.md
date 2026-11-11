# Notes for Claude: @mikeycalis X + Threads automation

The owner is not a programmer. Explain things simply, step by step, and stop when they need to do something themselves.

## Weekly routine (owner sends a Google Drive link with new reels, usually Monday)
1. Open the Drive folder/files with the Google Drive tools. Skip any file already listed in `inputs/processed_drive_files.json`.
2. Download each reel and turn the speech into text (ffmpeg + faster-whisper, English).
   The model downloads from huggingface.co: if that host is blocked, propose adding it to the environment.
3. Save each transcript to `inputs/transcripts/<YYYY-MM-DD>-<reel name>.txt`, record the Drive file id in
   `inputs/processed_drive_files.json`, commit and push.
4. Run the "Generate posts" workflow (dry_run=false) on GitHub, then tell the owner the posts are ready to review.

## How the system works
- `scripts/generate.py`: transcripts -> Claude -> 21 "pending" posts in `queue/queue.json`, transcripts moved to `inputs/used/`.
- `scripts/post.py`: hourly; posts the next "approved" post at the times in `config/settings.json` (UK time).
- Owner reviews by editing `queue/queue.json` on github.com (status: pending -> approved / rejected).
- `brand/brand.md` (voice, story) and `brand/playbook.md` (tips that work on X/Threads) are read by the generator.
  When the owner pastes useful info or videos, summarize it into short bullets in `brand/playbook.md`.
- Never put API keys in files; they are GitHub Secrets.

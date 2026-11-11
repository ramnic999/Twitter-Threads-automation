#!/usr/bin/env bash
# Commits changes to the queue and inputs back to the repo (used by the workflows).
set -e
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add queue inputs
if git diff --cached --quiet; then
  echo "No changes to save."
  exit 0
fi
git commit -m "$1"
# If you edited queue.json on github.com at the same moment, merge and retry.
for i in 1 2 3; do
  git pull --rebase && git push && exit 0
  sleep 5
done
echo "Could not save changes to the repo." && exit 1

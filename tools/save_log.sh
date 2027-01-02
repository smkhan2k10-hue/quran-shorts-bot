#!/usr/bin/env bash
# Save posted_log.json (+ trends.json, data/) to GitHub without losing what another run saved meanwhile.
set -u
git config user.name "quran-shorts-bot"
git config user.email "actions@users.noreply.github.com"
cp posted_log.json /tmp/ours_log.json
for i in 1 2 3 4; do
  git fetch -q origin "${GITHUB_REF_NAME:-main}"
  git show "origin/${GITHUB_REF_NAME:-main}:posted_log.json" > /tmp/theirs_log.json 2>/dev/null || echo '{}' > /tmp/theirs_log.json
  cp /tmp/ours_log.json posted_log.json
  python tools/merge_log.py posted_log.json /tmp/theirs_log.json
  git reset -q --mixed "origin/${GITHUB_REF_NAME:-main}"
  git add posted_log.json
  [ -f trends.json ] && git add trends.json
  [ -d data ] && git add data
  if git diff --cached --quiet; then echo "Nothing new to save."; exit 0; fi
  git commit -q -m "$1"
  if git push -q origin "HEAD:${GITHUB_REF_NAME:-main}"; then echo "Saved."; exit 0; fi
  echo "Push failed (someone else saved at the same time) - trying again..."
  sleep $((i * 5))
done
echo "Could not save posted_log.json"; exit 1

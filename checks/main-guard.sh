#!/usr/bin/env bash
# main-guard.sh — runs in main-guard.yml on every push to main.
# Commits in BEFORE..AFTER pass if: merge commit (2+ parents) | subject ends (#N) |
# committer is github-actions[bot]. Anything else is a violation:
#   report on the "main-guard" issue, then restore main to BEFORE —
#   only if remote main still == AFTER (never clobbers a newer push).
# Env: BEFORE AFTER ACTOR GH_TOKEN GITHUB_REPOSITORY.
# Local test: bash checks/main-guard.sh --dry-run <before-sha> <after-sha>
set -u
DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then
  DRY_RUN=1; BEFORE="$2"; AFTER="$3"; shift 3
else
  BEFORE="${BEFORE:-}"; AFTER="${AFTER:-}"
fi
ACTOR="${ACTOR:-unknown}"
GH_TOKEN="${GH_TOKEN:-}"
GITHUB_REPOSITORY="${GITHUB_REPOSITORY:-local}"
ZERO="0000000000000000000000000000000000000000"

[ -z "$BEFORE" ] || [ -z "$AFTER" ] && { echo "main-guard: BEFORE/AFTER not set"; exit 0; }
[ "$BEFORE" = "$ZERO" ] && { echo "main-guard: branch creation push — nothing to guard"; exit 0; }

# Bootstrap: the guard cannot judge pushes that predate its own installation.
if ! git cat-file -e "$BEFORE:checks/main-guard.sh" 2>/dev/null; then
  echo "main-guard: guard not present at $BEFORE — bootstrap push, allowing."
  exit 0
fi

# git log classifies; git rev-list --parents -n1 prints "sha p1 [p2]" → word count 3+ = merge.
violations=""
echo "main-guard: classifying $BEFORE..$AFTER"
for sha in $(git rev-list "$BEFORE..$AFTER"); do
  words=$(git rev-list --parents -n1 "$sha" | wc -w)
  subject=$(git log -1 --format=%s "$sha")
  committer=$(git log -1 --format=%cn "$sha")
  kind="VIOLATION"
  if [ "$words" -ge 3 ]; then
    kind="ok(merge-commit)"
  elif [ "$committer" = "github-actions[bot]" ]; then
    kind="ok(guard-bot)"
  elif printf '%s' "$subject" | grep -qE '\(?#[0-9]+\)?$'; then
    kind="ok(pr-reference)"
  fi
  echo "  $kind  $sha  $subject"
  if [ "$kind" = "VIOLATION" ]; then
    violations="$violations  - $sha $subject (committer: $committer)\n"
  fi
done

if [ -z "$violations" ]; then
  echo "main-guard: push is clean (PR merges / bot only)."
  exit 0
fi

echo "main-guard: VIOLATIONS by $ACTOR:"
printf '%b' "$violations"

if [ "$DRY_RUN" = "1" ]; then
  echo "main-guard: dry-run — no revert, no report."
  exit 1
fi

# --- Report on the persistent guard issue (comment if it exists, else create).
title="main-guard: unauthorized pushes to main"
body="Actor: **$ACTOR\

Commits pushed directly to main (reverted):
$(printf '%b' "$violations")

main was restored to \`$BEFORE\`.
Next time: work on a \`<actor>/<task-slug>\` branch and open a PR — see AGENTS.md."
if [ -n "$GH_TOKEN" ]; then
  num=$(gh api "repos/$GITHUB_REPOSITORY/issues?state=open" --jq "[.[] | select(.title == \"$title\") | .number] | first // empty" 2>/dev/null)
  if [ -n "$num" ]; then
    gh api "repos/$GITHUB_REPOSITORY/issues/$num/comments" -f body="$body" >/dev/null 2>&1 || true
  else
    gh api "repos/$GITHUB_REPOSITORY/issues" -f title="$title" -f body="$body" >/dev/null 2>&1 || true
  fi
else
  echo "(no GH_TOKEN — skipping issue report)"
fi

# --- Revert, but only if main still points at AFTER (never clobber a newer push).
current=$(git ls-remote origin refs/heads/main | cut -f1)
if [ "$current" != "$AFTER" ]; then
  echo "main-guard: main has moved on ($current != $AFTER) — NOT reverting, report only."
else
  echo "main-guard: restoring main to $BEFORE"
  git push --force origin "$BEFORE:refs/heads/main" || echo "main-guard: revert push FAILED (manual cleanup needed)" >&2
fi

exit 1

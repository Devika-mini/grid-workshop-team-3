#!/usr/bin/env bash
# check-discipline.sh — fail-first discipline check. Exit 0 = clean, exit 1 = violation.
# Runs in CI (ci.yml) on every PR/push and locally before asking for review:
#   bash checks/check-discipline.sh
set -u
cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)" || exit 1

fail() { echo "DISCIPLINE VIOLATION: $1" >&2; exit 1; }

# --- 1. Conflict-marker leftovers: a tracked file with BOTH opening and closing markers.
conflict_files=""
while IFS= read -r f; do
  [ -z "$f" ] && continue
  if git grep -qE '^>{7} ' -- "$f" 2>/dev/null; then
    conflict_files="$conflict_files $f"
  fi
done < <(git grep -lE '^<{7} ' 2>/dev/null || true)
[ -n "$conflict_files" ] && fail "unresolved conflict markers in:$conflict_files"

# --- 2. Secret-looking strings in tracked files (any file type).
secret_patterns='ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-ant-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY'
secret_hits=$(git grep -nE "$secret_patterns" 2>/dev/null | head -5 || true)
[ -n "$secret_hits" ] && fail "possible secret committed (first hits): $(echo "$secret_hits" | head -2 | cut -c1-120)"

# --- 3. Failing-test camouflage: tests disabled/skipped in the diff vs main, if origin/main exists.
if git rev-parse -q --verify origin/main >/dev/null 2>&1; then
  diff_range="origin/main...HEAD"
  camo=$(git diff "$diff_range" -- 'test*' 'tests/*' 2>/dev/null | grep -E '^\+.*(skip|xfail|pytest\.mark\.skip|@t\.Skip|it\.skip)' | head -3 || true)
  [ -n "$camo" ] && fail "tests added as skipped/disabled — enable them or remove them openly: $camo"
fi


# --- collector secrets (grid workshop) ---
if git ls-files | grep -qE '(^|/)\.env$'; then
  echo "FAIL: .env is gitignored local config and must never be tracked (make setup writes it)."
  exit 1
fi
if git grep -nE 'COLLECTOR_TOKEN=[A-Za-z0-9_-]{8,}' -- . ':!*.md' ':!*.example.json' 2>/dev/null; then
  echo "FAIL: possible hardcoded collector token in a tracked file."
  exit 1
fi

echo "DISCIPLINE OK: no conflict markers, no secret patterns, no camouflaged tests"

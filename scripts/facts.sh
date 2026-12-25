#!/bin/sh
# Every number the entry may quote, counted now from the build output and the repo. Writes docs/facts.json.
# Needs `make build` to have run on this machine (the match data is licensed and is not in the repo).
cd "$(dirname "$0")/.." || exit 1
py=.venv/bin/python
[ -x "$py" ] || py=python3
if [ ! -f web/public/local/rounds.json ] || [ ! -f web/public/pooled.json ]; then
  echo "No counts to read. Run make build first (it needs the match data on this machine)." >&2
  exit 1
fi
commits=$(git rev-list --count HEAD 2>/dev/null || echo 0)
first=$(git log --reverse --format=%cI 2>/dev/null | head -1)
last=$(git log -1 --format=%cI 2>/dev/null)
files=$(git ls-files 2>/dev/null | wc -l | tr -d ' ')
loc=$(git ls-files 2>/dev/null | grep -Ev '(lock|\.json|\.md|\.svg|\.png|\.jpg|\.mp4)$' | xargs cat 2>/dev/null | wc -l | tr -d ' ')
tests=$("$py" -m pytest -q --collect-only tests 2>/dev/null | grep -Eo '^[0-9]+ tests?' | grep -Eo '[0-9]+')
views=$(node scripts/teamviews.mjs 2>/dev/null) || views=""
[ -n "$views" ] || views='{}'
extra=$(printf '{"repo": {"commits": %s, "first_commit": "%s", "last_commit": "%s", "tracked_files": %s, "lines_of_code": %s, "tests": %s}, "team_lines": %s}' \
  "$commits" "$first" "$last" "$files" "$loc" "${tests:-0}" "$views")
"$py" -m wst.facts "$extra" || exit 1
[ "$views" = '{}' ] && echo "Team line counts are missing: node could not run scripts/teamviews.mjs."
echo "Repo: $commits commits, $files tracked files, ${tests:-0} tests."
echo "Written to docs/facts.json."

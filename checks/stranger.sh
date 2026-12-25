#!/bin/sh
# stranger: a fresh clone, with no match data, follows the README alone: install, tests, page build.
# The README must have a line containing "without the match data" followed by one fenced block of commands.
# Run: sh checks/stranger.sh
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fails=""
add() { fails="$fails${fails:+ || }$1"; }
git clone -q "$root" "$tmp/repo" || { echo "stranger FAIL: expected a clone; saw git clone fail"; exit 1; }
cd "$tmp/repo" || exit 1
export STL_DATA_DIR="$tmp/no-data"

if ! grep -Eqs "MIT License|Apache License|BSD [23]-Clause" LICENSE; then add "expected a LICENSE file with an open source licence; saw none"; fi
if ! head -12 README.md | grep -qi "licen"; then add "expected the licence named in the first 12 lines of README.md; saw none"; fi
if [ -n "$(git ls-files | grep -E '\.zst$|^web/public/local/|\.duckdb$')" ]; then add "expected no match data in the clone; saw some"; fi

awk 'tolower($0) ~ /without the match data/ {f=1} f && /^```/ {n++; next} f && n==1 {print} n==2 {exit}' README.md > "$tmp/steps.sh"
if [ ! -s "$tmp/steps.sh" ]; then
  add "expected README steps under 'without the match data'; saw none (today's steps stop at make spike, which needs the data)"
else
  ( sh -e "$tmp/steps.sh" > "$tmp/out.txt" 2>&1 ) & pid=$!
  ( sleep 75; kill $pid 2>/dev/null ) & timer=$!
  wait $pid; code=$?
  kill $timer 2>/dev/null
  tests=$(grep -Eo "[0-9]+ passed" "$tmp/out.txt" | tail -1)
  [ $code -eq 0 ] || add "expected the README steps to exit 0 inside 75 s; saw exit $code: $(tail -2 "$tmp/out.txt" | tr '\n' ' ')"
  [ -n "$tests" ] || add "expected the README steps to run the tests; saw no 'passed' line"
  [ -f web/dist/index.html ] || add "expected the README steps to build the page into web/dist; saw no web/dist/index.html"
  if [ -x .venv/bin/python ]; then
    out=$(make build 2>&1); code=$?
    if [ $code -eq 0 ] || echo "$out" | grep -q Traceback; then add "expected make build with no data to stop with one plain line; saw exit $code: $(echo "$out" | tail -1)"; fi
  fi
fi
if [ -n "$fails" ]; then echo "stranger FAIL: $fails"; exit 1; fi
echo "stranger PASS: fresh clone, no match data: licence at the top, README steps ran, $tests, page built, make build says plainly that the data is missing"

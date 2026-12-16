#!/usr/bin/env bash
set -euo pipefail
base=$(cd "$(dirname "$0")/.." && pwd)
task="$base/bin/team-task"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/bin" "$work/repo" "$work/home"
export HOME="$work/home" PATH="$work/bin:$PATH" CLAUDE_BIN="$work/bin/claude"
unset CLAUDE_DAILY_BUDGET CLAUDE_AUTO_MAX
cat > "$work/bin/codex" <<'SCRIPT'
#!/bin/bash
set -eu
test "$1" != login || exit 0
test "$1" = exec
cat >/dev/null
test ! -f .env
if [[ " $* " == *' workspace-write '* ]]; then
  echo 'answer=42' > value.py
  if [[ ${BAD:-} == scope ]]; then echo bad > extra.py; fi
  if [[ ${BAD:-} == tests ]]; then echo 'answer=1' > value.py; fi
  if [[ ${BAD:-} == ignored ]]; then echo hi > ignored.txt; fi
  if [[ ${BAD:-} == limit ]]; then exit 4; fi
else
  [[ " $* " == *' read-only '* ]]
  if [[ ${BAD:-} == mutation ]]; then echo altered > value.py; fi
fi
answer=APPROVE
if [[ ${BAD:-} == veto ]]; then answer=REQUEST_CHANGES; fi
echo '{"type":"item.completed","item":{"type":"agent_message","text":"'"$answer"'"}}'
echo '{"type":"turn.completed","usage":{"input_tokens":10,"output_tokens":2}}'
SCRIPT
cat > "$work/bin/claude" <<'SCRIPT'
#!/bin/bash
set -eu
test "$1" != auth || exit 0
test ! -f .env
case "$2" in
  REVIEW*) result='{"verdict":"approve","summary":"ok","findings":[]}'; if [[ ${BAD:-} == veto ]]; then result='{"verdict":"changes_requested","summary":"fail","findings":[]}'; fi;;
  QUESTION*) result='{"answer":"Read only test","references":[],"confidence":"high"}';;
  TASK*) echo 'answer=42' > value.py; result='{"status":"done","summary":"test","files_changed":["value.py"],"verify":[],"test_plan":[],"blockers":[]}';;
  *) exit 2;;
esac
echo '{"type":"result","subtype":"success","is_error":false,"structured_output":'"$result"',"session_id":"mock","total_cost_usd":0.1,"num_turns":1}'
SCRIPT
cat > "$work/bin/agy" <<'SCRIPT'
#!/bin/bash
echo ai-orchestrator
SCRIPT
chmod +x "$work/bin/"*
cd "$work/repo"
git init -q
echo 'answer=0' > value.py
echo 'EXAMPLE=ignored' > .env
echo ignored.txt > .gitignore
printf 'import unittest\nfrom value import answer\nclass T(unittest.TestCase):\n    def test_value(self): self.assertEqual(answer,42)\n' > test_value.py
git add . && git -c user.name=Example -c user.email=test@example.org -c commit.gpgsign=false commit -qm seed
build(){ "$task" build "set answer" --writer "$1" --scope value.py --test python --mode "${2:-team}"; }
latest(){ sed -n 's/^Private run: //p' "$work/result" | head -1; }
blocked(){ if "$@" > "$work/denied" 2>&1; then echo "Expected failure $*"; exit 1; fi; }
"$task" doctor
"$task" map "describe"
"$task" debate $'compare\ntwo options'
"$task" teach "explain"
for writer in codex claude; do
  build "$writer" learning > "$work/result" || { cat "$work/result"; exit 1; }
  dir=$(latest)
  jq -e '.status=="REVIEWED" and (.calls|length)==3 and .calls[0].provider!=.calls[1].provider and .skipped==1' "$dir/state.json" >/dev/null
  test "$(cat value.py)" = answer=0
  "$task" apply "${dir##*/}"
  grep -qx 'answer=42' value.py
  git restore value.py
  blocked "$task" apply "${dir##*/}"
  BAD=veto blocked build "$writer"
done
BAD=scope blocked build codex
BAD=tests blocked build codex
BAD=limit blocked build codex
BAD=mutation blocked "$task" ask test
build codex economy > "$work/result"
id=$(basename "$(latest)")
blocked "$task" apply "$id"
"$task" review "$id" > "$work/result"
dir=$(latest)
echo tamper >> "$dir/change.patch"
blocked "$task" apply "${dir##*/}"
touch unsaved
blocked build claude
rm unsaved
"$task" status > /dev/null
"$task" usage > /dev/null
(
  flock -n 9
  "$task" status >/dev/null
  "$task" usage >/dev/null
  blocked "$task" map test
) 9>.git/alsayed/lock
test -z "$(git status --porcelain)"
echo 'PASS offline integration, mocked providers. No real AI calls.'

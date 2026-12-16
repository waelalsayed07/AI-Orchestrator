#!/usr/bin/env bash
# Both provider CLIs are replaced. Set REAL_DOTNET=1 for the real xUnit suite.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
team="$root/bin/team-task"
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
mkdir -p "$temp/bin"
export PATH="$temp/bin:$PATH" CLAUDE_BIN="$temp/bin/claude"
export EVIDENCE="$temp"
unset CLAUDE_DAILY_BUDGET CLAUDE_AUTO_MAX
cat > "$temp/bin/codex" <<'MOCK'
#!/usr/bin/env python3
import sys,json,pathlib,os
spec=sys.stdin.read()
assert "DecimalPolicy42" in spec
if "workspace-write" not in sys.argv: assert "snapshot_base_commit" in spec and "git diff HEAD" in spec
if 'workspace-write' in sys.argv:
    assert 'VERIFY: delegated' in spec
    with open('Calculator.cs','a') as f: f.write('// writer change\n')
    answer='x'*17500+' Warning: VSTest socket blocked'
    print(json.dumps(dict(type='item.completed',item=dict(type='command_execution',command='dotnet test --no-restore',exit_code=1,status='failed'))))
else: answer='APPROVE'
print(json.dumps(dict(type='item.completed',item=dict(type='agent_message',text=answer))))
print(json.dumps(dict(type='turn.completed',usage=dict(input_tokens=17))))
MOCK
cat > "$temp/bin/claude" <<'MOCK'
#!/usr/bin/env bash
set -eu
[[ "$2" == *"DecimalPolicy42"* ]]
case "$2" in
  REVIEW*)
    printf '%s' "$2" > "$EVIDENCE/review"
    result='{"verdict":"approve","summary":"reviewed","findings":[]}';;
  TASK*)
    [[ "$2" == *"VERIFY: delegated"* ]]
    echo '// change by claude' >> Calculator.cs
    result='{"status":"done","summary":"deferred","files_changed":["Calculator.cs"],"verify":[{"cmd":"dotnet test","result":"skipped","detail":"delegated"}],"test_plan":[],"blockers":[]}';;
  *) exit 1;;
esac
echo '{"type":"result","subtype":"success","is_error":false,"structured_output":'"$result"',"session_id":"mock","total_cost_usd":0.1,"num_turns":1}'
MOCK
if [[ ${REAL_DOTNET:-0} == 1 ]]; then
  # Use the SDK's existing package cache and the pre-restored demo.
  cd "$1"
else
  mkdir -p "$temp/home/.nuget/packages"
  export HOME="$temp/home"
  cp -r "$root/examples/dotnet" "$temp/repo"
  cd "$temp/repo"
  git init -q && git add -f . && git -c user.name=T -c user.email=t@example.org -c commit.gpgSign=false commit -qm baseline
  cat > "$temp/bin/dotnet" <<'MOCK'
#!/bin/bash
if [[ $1 == restore ]]; then exit 0; fi
[[ "$*" == 'test --no-restore' ]] || exit 3
case ${SIM:-} in
  skipped) echo 'Failed: 0, Passed: 0, Skipped: 6, Total: 6';;
  error) echo 'Failed: 0, Passed: 6, Skipped: 0, Total: 6'; exit 1;;
  *) echo 'Passed!  - Failed: 0, Passed: 6, Skipped: 0, Total: 6';;
esac
MOCK
fi
chmod +x "$temp/bin/"*
build(){
  "$team" build $'Keep all tests.\nAdd a comment.' --test dotnet --writer "$1" --scope Calculator.cs --mode "$2" > "$temp/out"
}
run_path(){ sed -n 's/^Private run: //p' "$temp/out"; }
"$team" remember "DecimalPolicy42" --scope Calculator.cs
build codex economy
original=$(run_path)
jq -e '.review_reference=="HEAD" and .snapshot_base_commit!=.original_base_commit and .original_base_commit==.base and (.decision_ids|length)==1' "$original/handoff.json" >/dev/null
jq -e '.runner.passed==6 and .runner.status=="PASSED" and .writer_report.checks[0].exit_code==1 and (.summary|endswith("socket blocked"))' "$original/handoff.json" >/dev/null
"$team" review "${original##*/}" > "$temp/out"
grep -Fq 'Warning: VSTest socket blocked' "$temp/review"
jq -e --arg id "${original##*/}" '.runner.run_id==$id and .runner.passed==6 and .status=="REVIEWED"' "$(run_path)/state.json" >/dev/null
build claude team
jq -e '.writer=="claude" and .writer_report.checks[0].result=="skipped" and .runner.passed==6' "$(run_path)/handoff.json" >/dev/null
if [[ ${REAL_DOTNET:-0} != 1 ]]; then
  for sim in skipped error; do
    if SIM=$sim build codex team; then exit 1; fi
    jq -e '.status=="BLOCKED" and .runner.status!="PASSED" and (.calls|length)==1' "$(run_path)/state.json" >/dev/null
  done
fi
test -z "$(git status --porcelain)"
echo "PASS .NET runner and full handoff in both directions (real SDK=${REAL_DOTNET:-0}, mock agents)"

#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
team="$root/bin/team-task"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export HOME="$tmp"
cp -r "$root/examples/dotnet" "$tmp/lab"
cd "$tmp/lab"
git init -q
git config user.name Example
git config user.email example@example.org
mkdir -p secrets
echo 'class NeverSend {}' > secrets/Credentials.cs
ln -s Calculator.cs Alias.cs
echo 'TOPSECRET' > .env
git add -f .
git commit -qm baseline
"$team" index | jq -e '.indexed==4 and .refreshed==4' >/dev/null
"$team" index | jq -e '.refreshed==0 and .reused==4' >/dev/null
! grep -E 'TOPSECRET|Credentials|NeverSend|Alias.cs' .git/alsayed/index.json || exit 1
"$team" context Divide | jq -e '.context.files[0].path=="Calculator.cs" and .context.files[0].symbols[0][0]=="Divide"' >/dev/null
if "$team" remember unsafe --scope secrets/Credentials.cs 2>/dev/null; then exit 1; fi
"$team" remember "Use decimal for Divide and document rounding." --scope Calculator.cs
"$team" remember "Use xUnit for formula tests." --scope CalculatorTests.cs
"$team" context Divide | jq -e '.bytes<=.budget and (.context.decisions|length)==1' >/dev/null
"$team" memory | jq -e 'all(.[]; .status=="ACTIVE")' >/dev/null
echo '// change' >> Calculator.cs
if "$team" index 2>/dev/null; then exit 1; fi
git commit -qam changed
"$team" index | jq -e '.refreshed==1 and .reused==3' >/dev/null
"$team" memory | jq -e '.[0].status=="STALE" and .[1].status=="ACTIVE"' >/dev/null
"$team" context Divide --scope Calculator.cs | jq -e '(.stale|length)==1 and (.context.decisions|length)==0' >/dev/null
id=$("$team" memory | jq -r '.[1].id')
"$team" retire "$id"
"$team" memory | jq -e '.[1].status=="RETIRED"' >/dev/null
git rm -q CalculatorTests.cs
git commit -qm removed
"$team" index | jq -e '.indexed==3 and .removed==1' >/dev/null
for i in {1..8}; do "$team" remember "قرار $i $(printf '%0300d' 0)" --scope Calculator.cs >/dev/null; done
"$team" context Divide --scope Calculator.cs | jq -e '.bytes<=.budget and (.omitted|length)>0 and (.context.decisions|length)>0 and (.context.decisions|length)<8' >/dev/null
git clone -q --local . "$tmp/fresh"
cd "$tmp/fresh"
"$team" memory | jq -e 'length==0' >/dev/null
echo 'PASS incremental indexing, scoped decisions, budget, retirement and checkout isolation'

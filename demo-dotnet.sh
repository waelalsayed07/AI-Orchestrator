#!/usr/bin/env bash
set -euo pipefail
umask 077
src=$(cd "$(dirname "$0")" && pwd)/examples/dotnet
dest="${1:-$HOME/alsayed-dotnet-demo}"
[[ $dest = /* ]] || { echo 'Supply an absolute path'; exit 1; }
if ! command -v dotnet >/dev/null; then echo 'Install .NET SDK 10 or 8 first'; exit 1; fi
sdks=$(dotnet --list-sdks)
if grep -q '^10\.' <<< "$sdks"; then target=net10.0
elif grep -q '^8\.' <<< "$sdks"; then target=net8.0
else echo 'Need .NET SDK 10 or 8'; exit 1; fi
mkdir -- "$dest" || { echo 'Choose a new directory. No existing files overwritten.'; exit 1; }
cp "$src"/{AGENTS.md,.gitignore,Calculator.cs,CalculatorTests.cs,CalculatorLab.csproj} "$dest/"
cd "$dest"
sed -i "s/net10.0/$target/" CalculatorLab.csproj
git init -q -b main
git add -f -- .gitignore AGENTS.md Calculator.cs CalculatorTests.cs CalculatorLab.csproj
git -c core.hooksPath=/dev/null -c user.name=Demo -c user.email=demo@localhost -c commit.gpgSign=false commit -qm 'C# calculator baseline with six xUnit tests'
export DOTNET_CLI_UI_LANGUAGE=en
dotnet restore
output=$(dotnet test --no-restore 2>&1) || { echo "$output"; exit 1; }
echo "$output"
grep -Eq 'Passed:[[:space:]]*6([^0-9]|$)' <<< "$output" || { echo 'Check test count'; exit 1; }
echo "Ready: $dest ($target)"

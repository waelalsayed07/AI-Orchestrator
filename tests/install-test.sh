#!/usr/bin/env bash
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export HOME="$tmp/home"
mkdir -p "$HOME/.local/bin"
export PATH="$HOME/.local/bin:$PATH"
unset ANTHROPIC_API_KEY OPENAI_API_KEY ANTHROPIC_AUTH_TOKEN GEMINI_API_KEY CLAUDE_CODE_OAUTH_TOKEN
cat > "$HOME/.local/bin/agy" <<'SCRIPT'
#!/usr/bin/env bash
set -eu
case "$1 $2" in
'login --status') exit 0;;
'plugin validate') test -f "$3/plugin.json";;
'plugin install') test -f "$3/plugin.json"; touch "$HOME/installed";;
'plugin list') if test -e "$HOME/installed"; then echo "- ai-orchestrator (${STATE:-enabled}, 0.1.3)"; fi;;
*) exit 18;;
esac
SCRIPT
for name in claude codex; do printf '#!/bin/bash\nexit 0\n' > "$HOME/.local/bin/$name"; done
chmod +x "$HOME/.local/bin/"*
bash "$root/setup.sh" --connect
cd "$HOME/alsayed-demo"
team-task doctor
team-task status
team-task index | jq -e ".indexed>0" >/dev/null
test -f "$HOME/.local/share/ai-orchestrator/current/bridge/claude-task.sh"
test -z "$(git status --porcelain)"
echo 'PASS fake install'

legacy="$HOME/.local/share/alsayed-orchestrator"
prev="$legacy/0.1.0-example"
link="$HOME/.local/bin/team-task"
mkdir -p "$prev/bin" "$prev/plugin"
ln -s "$prev" "$legacy/current"
printf '#!/bin/sh\necho legacy\n' > "$prev/bin/team-task"
chmod +x "$prev/bin/team-task"
echo '{"name":"alsayed-orchestrator","version":"0.1.0"}' > "$prev/plugin/plugin.json"
ln -sfnT "$prev/bin/team-task" "$link"
if bash "$root/setup.sh" --install; then exit 1; fi
test "$(readlink "$link")" = "$prev/bin/team-task"
ln -sfnT "$legacy/current/bin/team-task" "$link"
rm "$HOME/installed"
if STATE=disabled bash "$root/setup.sh" --install; then exit 1; fi
test "$(team-task)" = legacy
rm "$HOME/installed"
bash "$root/setup.sh" --install
test "$(readlink "$link")" = "$HOME/.local/share/ai-orchestrator/current/bin/team-task"
team-task doctor
test "$("$HOME/.local/share/ai-orchestrator/current/previous-team-task")" = legacy
echo 'PASS legacy migration, unrelated link protection, disabled plugin and backup'

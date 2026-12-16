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
'plugin list') if test -e "$HOME/installed"; then echo ai-orchestrator; fi;;
*) exit 18;;
esac
SCRIPT
for name in claude codex; do printf '#!/bin/bash\nexit 0\n' > "$HOME/.local/bin/$name"; done
chmod +x "$HOME/.local/bin/"*
bash "$root/setup.sh" --connect
cd "$HOME/alsayed-demo"
team-task doctor
team-task status
test -f "$HOME/.local/share/ai-orchestrator/current/bridge/claude-task.sh"
test -z "$(git status --porcelain)"
echo 'PASS fake install'

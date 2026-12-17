#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$(readlink -f "$0")")"
export PATH="$HOME/.local/bin:$HOME/.codex/bin:$HOME/.agy/bin:$HOME/.antigravity/bin:$PATH"
if [[ ${1:-} == --test ]]; then
  chmod u+x bin/team-task
  bash tests/offline.sh
  python3 -B tests/profiles.py
  exit
fi
if [[ $EUID == 0 ]]; then echo 'Run as an unprivileged development user.' >&2; exit 1; fi
if [[ ${1:-} == --doctor ]]; then exec python3 bin/team-task doctor; fi
if [[ ${1:-} != --connect && ${1:-} != --install ]]; then echo 'Use --test, --doctor, --install (local plugin only) or --connect (install missing CLIs, sign in, install plugin and create demo).'; exit 2; fi
for dep in git python3 jq curl bash tar; do command -v "$dep" >/dev/null || { echo "Missing $dep. Ask your server administrator to install it."; exit 1; }; done
chmod u+x bin/team-task
bash tests/offline.sh > /dev/null
python3 -B tests/profiles.py
printf 'Offline tests passed. Linux user: %s\n' "$(whoami)"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
if [[ $1 == --connect ]]; then
  install_cli(){
    if ! command -v "$1" >/dev/null; then
      echo "Installing missing $1 using $2"
      curl --proto '=https' --proto-redir '=https' --fail --show-error --silent --location "$2" -o "$tmp/$1.sh"
      "$3" "$tmp/$1.sh"
      hash -r
      command -v "$1" >/dev/null || { echo "Add $1 to PATH and rerun this command."; exit 1; }
    fi
  }
  install_cli codex https://chatgpt.com/codex/install.sh sh
  install_cli claude https://claude.ai/install.sh bash
  install_cli agy https://antigravity.google/cli/install.sh bash
  if [[ -n ${ANTHROPIC_API_KEY:-}${OPENAI_API_KEY:-}${ANTHROPIC_AUTH_TOKEN:-}${GEMINI_API_KEY:-}${CLAUDE_CODE_OAUTH_TOKEN:-} ]]; then
    echo 'Credential overrides detected. Use a clean shell for personal account login. No secrets were printed.' >&2
    exit 2
  fi
  echo 'Sign in only on official pages. Keep codes private.'
  (cd "$tmp"
    codex login status >/dev/null 2>&1 || codex login --device-auth
    claude auth status >/dev/null 2>&1 || claude auth login
    agy login --status >/dev/null 2>&1 || agy login --no-browser
  )
fi
agy plugin validate "$PWD/plugin"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/ai-orchestrator"
dst="$HOME/.local/share/ai-orchestrator"
link="$HOME/.local/bin/team-task"
legacy="$HOME/.local/share/alsayed-orchestrator"
old="$legacy/current/bin/team-task"
migrate=0
if [[ -L "$link" && $(readlink "$link") == "$old" ]]; then
  prior=$(readlink -e "$legacy/current") || exit 1
  [[ -L "$legacy/current" && ${prior%/*} == "$legacy" && -O "$prior" &&
     -x "$old" && ! -L "$old" && $(readlink -e "$old") == "$prior/bin/team-task" ]] &&
    jq -e '.name == "alsayed-orchestrator" and (.version=="0.1.0" or .version=="0.1.1")' "$prior/plugin/plugin.json" >/dev/null ||
    { echo 'Unrecognized legacy installation. Nothing replaced.' >&2; exit 1; }
  migrate=1
elif [[ -e "$link" || -L "$link" ]]; then
  [[ -L "$link" && $(readlink "$link") == "$dst/current/bin/team-task" ]] || { echo "Refusing to replace an unrelated $link"; exit 1; }
fi
version=$(python3 bin/team-task --version | cut -d" " -f2)
ver=$(mktemp -d "$dst/$version-XXXXXXXX")
cp -R bin plugin bridge LICENSE "$ver/"
chmod u+x "$ver/bin/team-task"
installed=$(agy plugin list)
listed(){ grep -Eq '^[[:space:]]*(-[[:space:]]+)?ai-orchestrator([[:space:]]|$)' <<< "$1"; }
if listed "$installed"; then
  echo 'Existing plugin retained. Updating the team-task runner.'
else
  agy plugin install "$ver/plugin"
fi
if ((migrate)); then
  # Leave the legacy plugin registered until the operator verifies the new one.
  # Check the new executable directly before moving the user's command.
  ln -s "$old" "$ver/previous-team-task"
  echo "Legacy runner preserved at $ver/previous-team-task"
  "$ver/bin/team-task" doctor
  after=$(agy plugin list)
  grep -Eq '^[[:space:]]*-[[:space:]]+ai-orchestrator \(enabled,' <<< "$after" ||
    { echo 'New plugin not enabled. Old runner retained.' >&2; exit 1; }
  [[ $(readlink "$link") == "$old" ]] || exit 1
fi
ln -sfnT "$ver" "$dst/current"
ln -sfnT "$dst/current/bin/team-task" "$link"
if ((migrate)); then
  echo 'Migrated. Verify agy plugin list before removing only alsayed-orchestrator.'
  if [[ $1 == --install ]]; then exit 0; fi
fi
if [[ $1 == --connect ]]; then
  demo="$HOME/alsayed-demo"
  if [[ ! -e "$demo" && ! -L "$demo" ]]; then
    mkdir "$demo"
    cp examples/{AGENTS.md,calc.py,test_calc.py} "$demo/"
    git -C "$demo" init -q
    git -C "$demo" -c core.hooksPath=/dev/null add -- AGENTS.md calc.py test_calc.py
    git -C "$demo" -c core.hooksPath=/dev/null -c user.name=Demo -c user.email=demo@localhost -c commit.gpgSign=false commit -qm 'Offline demo baseline'
    (cd "$demo" && python3 -B -m unittest discover -v)
  else
    echo 'Existing ~/alsayed-demo left untouched.'
  fi
fi
echo 'From other terminals ensure ~/.local/bin is on PATH.'
"$link" doctor

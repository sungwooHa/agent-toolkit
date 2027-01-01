#!/usr/bin/env bash
# Install one standalone skill into an existing Orca bot's skills directory.
set -euo pipefail

files=(SKILL.md LICENSE)
case "${1:-}" in
  app-scope) ;;
  bot-memory) files+=(scripts/memory_read_gate.py) ;;
  stats) files+=(stats.py) ;;
  debate) files+=(agents/openai.yaml scripts/coverage.py) ;;
  intent-alignment) files+=(agents/openai.yaml agents/intent_partner.toml agents/intent_interviewer.toml scripts/check_alignment_guard.py) ;;
  *) echo "usage: BOT_HOME=<bot home> $0 app-scope|bot-memory|debate|intent-alignment|stats" >&2; exit 2 ;;
esac
repo="$(cd "$(dirname "$0")" && cd -P ../.. && pwd -P)"
src="$repo/skills/$1"
dir="${BOT_HOME:?set BOT_HOME to the selected bot home}/skills"
[[ -f "$BOT_HOME/bot.json" && -d "$dir" && ! -L "$dir" ]] || {
  echo "expected bot.json and an existing, non-symlink skills directory" >&2
  exit 1
}
dst="$dir/$1"
mkdir "$dst"
# This run exclusively created the destination. Remove an incomplete copy on failure.
cleanup() {
  for file in "${files[@]}"; do
    rm -f "$dst/$file"
    if [[ "$file" == */* ]]; then rmdir "$dst/${file%/*}" 2>/dev/null || true; fi
  done
  rmdir "$dst"
}
trap cleanup EXIT
for file in "${files[@]}"; do
  if [[ "$file" == */* ]]; then mkdir -p "$dst/${file%/*}"; fi
  cp "$src/$file" "$dst/$file"
  cmp "$src/$file" "$dst/$file"
done
trap - EXIT

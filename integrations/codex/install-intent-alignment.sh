#!/usr/bin/env bash
set -euo pipefail

package="$(cd "$(dirname "$0")" && pwd -P)"
repo="$(cd "$package/../.." && pwd -P)"
agent_dir="${CODEX_HOME:-$HOME/.codex}/agents"
sources=(
  "$repo/skills/intent-alignment"
  "$repo/skills/intent-alignment/agents/intent_partner.toml"
  "$repo/skills/intent-alignment/agents/intent_interviewer.toml"
)
parents=("$HOME/.agents/skills" "$agent_dir" "$agent_dir")

# Only repair stale role links made by an earlier installer in this clone.
legacy_role() {
  [[ "$1" == "$agent_dir/"* && -L "$1" && ! -e "$1" &&
     "$(readlink "$1")" == "$repo/agents/${1##*/}" ]]
}

# Check all three destinations before creating any links.
for i in "${!sources[@]}"; do
  src="${sources[i]}"
  dest="${parents[i]}/${src##*/}"
  if [[ ! -e "$src" ]]; then
    echo "패키지 파일 누락: $src" >&2
    exit 1
  fi
  if [[ -L "$dest" && "$dest" -ef "$src" ]]; then continue; fi
  if legacy_role "$dest"; then continue; fi
  if [[ -e "$dest" || -L "$dest" ]]; then
    echo "기존 항목을 보존했습니다. 설치하려면 먼저 이 경로를 옮겨 주세요: $dest" >&2
    exit 1
  fi
done

for i in "${!sources[@]}"; do
  src="${sources[i]}"
  parent="${parents[i]}"
  dest="$parent/${src##*/}"
  if [[ -L "$dest" && "$dest" -ef "$src" ]]; then continue; fi
  if legacy_role "$dest"; then
    ln -sfn "$src" "$dest"
    continue
  fi
  mkdir -p "$parent"
  ln -s "$src" "$parent/"
done
echo "intent-alignment와 두 역할을 연결했습니다. 새 Codex 세션에서 사용할 수 있습니다."

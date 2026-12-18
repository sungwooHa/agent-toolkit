#!/usr/bin/env bash
set -eu
exec python3 -I "$(dirname "$0")/scripts/install-skill.py" "$@"

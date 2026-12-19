#!/usr/bin/env bash
# Thin wrapper so CI / Makefiles can call: scripts/verify.sh <workspace> [verify.py flags]
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$here/verify.py" "$@"

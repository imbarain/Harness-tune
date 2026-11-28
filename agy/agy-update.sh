#!/usr/bin/env bash
set -u

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)" || exit 1

binary=$(type -P agy) || {
  printf 'agy-update: agy not found on PATH\n' >&2
  exit 127
}
"$binary" update "$@" || {
  update_rc=$?
  printf 'agy-update: agy update failed (exit %s)\n' "$update_rc" >&2
  exit "$update_rc"
}

python3 "$SCRIPT_DIR/patch-context.py" --mode apply --binary "$binary" || {
  patch_rc=$?
  printf 'agy-update: patch failed (exit %s)\n' "$patch_rc" >&2
  exit "$patch_rc"
}

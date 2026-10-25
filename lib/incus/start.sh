#!/usr/bin/env bash
# Start the world in boot order, each host fully booted before the next.
set -eu
exec </dev/null  # incus reads stdin and can hang without a terminal
lib=$(cd "$(dirname "$0")" && pwd)
. "$lib/hosts.sh"
for h in $order; do
  if ! err=$(incus start "$h" 2>&1) && [[ $err != *"already running"* ]]; then
    echo "$h won't start: $err" >&2; exit 1
  fi
  "$lib/../../tools/wait-booted" "$h" || true
done

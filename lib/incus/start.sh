#!/usr/bin/env bash
# Start the world in boot order, each host fully booted before the next.
set -eu
exec </dev/null  # incus reads stdin and can hang without a terminal
lib=$(cd "$(dirname "$0")" && pwd)
. "$lib/hosts.sh"
for h in $order; do
  incus start "$h" 2>/dev/null || true
  "$lib/../../tools/wait-booted" "$h" || true
done

#!/usr/bin/env bash
# Snapshot the world as "base" (stopped, so disks are consistent), then start it in boot order.
set -eu
exec </dev/null  # incus reads stdin and can hang without a terminal
lib=$(cd "$(dirname "$0")" && pwd)
. "$lib/hosts.sh"
incus stop $order
for h in $order; do incus snapshot delete "$h" base 2>/dev/null || true; incus snapshot create "$h" base; done
vols=$(volumes)
if [[ -n $vols ]]; then
  p=$(pool)
  for v in $vols; do
    incus storage volume snapshot delete "$p" "$v" base 2>/dev/null || true
    incus storage volume snapshot create "$p" "$v" base
  done
fi
"$lib/start.sh"

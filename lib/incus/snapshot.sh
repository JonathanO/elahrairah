#!/usr/bin/env bash
# Snapshot the world as "base" (stopped, so disks are consistent), then start it in boot order.
set -eu
exec </dev/null  # incus reads stdin and can hang without a terminal
lib=$(cd "$(dirname "$0")" && pwd)
. "$lib/hosts.sh"
incus stop $order
for h in $order; do incus snapshot delete "$h" base 2>/dev/null || true; incus snapshot create "$h" base; done
for v in $(volumes); do
  incus storage volume snapshot delete default "$v" base 2>/dev/null || true
  incus storage volume snapshot create default "$v" base
done
"$lib/start.sh"

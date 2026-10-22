#!/usr/bin/env bash
# Put the world back to its "base" snapshot.
set -eu
exec </dev/null  # incus reads stdin and can hang without a terminal
lib=$(cd "$(dirname "$0")" && pwd)
. "$lib/hosts.sh"
incus stop -f $order 2>/dev/null || true
for h in $order; do incus snapshot restore "$h" base; done
for v in $(volumes); do incus storage volume snapshot restore default "$v" base; done
"$lib/start.sh"

#!/usr/bin/env bash
# Put the world back to its "base" snapshot. Not the bastion: that's the learner's own machine (their
# tools, dotfiles, sessions); it's only started, if something turned it off.
set -eu
exec </dev/null  # incus reads stdin and can hang without a terminal
lib=$(cd "$(dirname "$0")" && pwd)
. "$lib/hosts.sh"
world=$(for h in $order; do [[ $(opt "$h" component) == bastion ]] || echo "$h"; done)
incus stop -f $world 2>/dev/null || true
for h in $world; do incus snapshot restore "$h" base & done
for j in $(jobs -p); do wait "$j"; done  # each, so a failed restore stops the reset
vols=$(volumes)
if [[ -n $vols ]]; then
  p=$(pool)
  for v in $vols; do incus storage volume snapshot restore "$p" "$v" base; done
fi
"$lib/start.sh"

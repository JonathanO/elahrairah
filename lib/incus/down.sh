#!/usr/bin/env bash
# Delete everything in Incus project "warren", keeping the base images.
set -eu
exec </dev/null  # incus reads stdin and can hang without a terminal
export INCUS_PROJECT=warren
incus project info warren >/dev/null 2>&1 || exit 0
for h in $(incus list -f csv -c n); do incus delete -f "$h"; done
for p in $(incus storage list -f csv -c n); do
  for v in $(incus storage volume list "$p" -f csv -c tn | awk -F, '$1=="custom"{print $2}'); do
    incus storage volume delete "$p" "$v"
  done
done
for n in $(incus network list --project default -f csv -c n | grep '^warren-'); do
  incus network delete "$n" --project default
done

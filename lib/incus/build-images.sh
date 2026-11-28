#!/usr/bin/env bash
# Build the world's base images (container and VM): Debian 13, the framework's base, the packages its
# components need, then the world's own image/image.sh. Images are named by a hash of their inputs,
# so changing any of them builds new ones. Writes the image name prefix to $WARREN_STATE/image.
set -eu
exec </dev/null
lib=$(cd "$(dirname "$0")" && pwd)
. "$lib/hosts.sh"
export INCUS_PROJECT=default  # images are shared from the default project

packages=""
for h in "${hosts[@]}"; do
  c=$(opt "$h" component)
  [[ -n $c ]] || continue
  d=$(component_dir "$c")
  [[ -f $d/packages ]] && packages+=" $(grep -v '^#' "$d/packages" | tr '\n' ' ')"
done
packages=$(tr ' ' '\n' <<<"$packages" | sort -u | tr '\n' ' ')
sum=$( { cat "$lib/base.sh"; echo "$packages"; [[ -d $WARREN_WORLD/image ]] && tar -C "$WARREN_WORLD/image" -cf - --sort=name --mtime=@0 .; } | sha256sum | cut -c1-8)
prefix=warren-$sum
echo "$prefix" > "$WARREN_STATE/image"

# The VM image only for a world with VMs: without KVM (an older Mac, a machine with virtualization off),
# Incus can't build one, and container-only worlds still run.
types=container
for h in "${hosts[@]}"; do [[ ${type[$h]} == vm ]] && types="container vm"; done
for t in $types; do
  incus image info "$prefix-$t" >/dev/null 2>&1 && continue
  b=build-$sum-$t
  incus launch images:debian/13 "$b" -q $([[ $t == vm ]] && echo --vm)
  until incus exec "$b" -- true 2>/dev/null; do sleep 3; done
  until incus exec "$b" -- getent hosts deb.debian.org >/dev/null 2>&1; do sleep 2; done
  incus file push "$lib/base.sh" "$b/tmp/base.sh" -q
  [[ -d $WARREN_WORLD/image ]] && incus file push -r -p "$WARREN_WORLD/image" "$b/tmp/image/" -q
  incus exec "$b" -- env PACKAGES="$packages" sh /tmp/base.sh
  incus stop "$b"
  incus publish "$b" --alias "$prefix-$t" --compression none -q
  incus delete "$b"
done

# Old builds pile up (~1.5 GB a pair, every input change makes one): keep this one and the two newest others.
incus image list -f csv -c luF |
  awk -F, -v keep="$prefix" '$1 ~ /^warren-[0-9a-f]+-(container|vm)$/ { p = substr($1, 1, 15); if (p != keep) print $2 "," p "," $3 }' |
  sort -r | awk -F, '!($2 in r) { r[$2] = ++n } r[$2] > 2 { print $3 }' | xargs -r -n1 incus image delete

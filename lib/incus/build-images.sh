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
declare -A comp_image_types=() comp_image_env=()
for h in "${hosts[@]}"; do
  c=$(opt "$h" component)
  [[ -n $c ]] || continue
  d=$(component_dir "$c")
  [[ -f $d/packages ]] && packages+=" $(grep -v '^#' "$d/packages" | tr '\n' ' ')"
  if [[ -f $d/image.sh ]]; then
    [[ ${comp_image_types[$c]:-} == *" ${type[$h]} "* ]] || comp_image_types[$c]="${comp_image_types[$c]:-} ${type[$h]} "
    # Only hash and pass options the component's image.sh declares (`# image-env: VAR1 VAR2`), so
    # per-host runtime options (like K8S_ROLE or K8S_MANAGED) don't bust the image cache.
    img_vars=$(sed -n 's/^# *image-env: *//p' "$d/image.sh")
    for v in $img_vars; do
      val=$(opt "$h" "$v")
      [[ -n $val ]] && comp_image_env[$c]="${comp_image_env[$c]:-}"$'\n'"$v=$val"
    done
  fi
done
packages=$(tr ' ' '\n' <<<"$packages" | sort -u | tr '\n' ' ')
comp_images=()
for c in "${!comp_image_types[@]}"; do comp_images+=("$c"); done
if ((${#comp_images[@]})); then
  IFS=$'\n' comp_images=($(printf '%s\n' "${comp_images[@]}" | sort)); unset IFS
fi
sum=$( {
  cat "$lib/base.sh"
  echo "$packages"
  for c in "${comp_images[@]}"; do
    echo "component:$c:$(tr ' ' '\n' <<<"${comp_image_types[$c]}" | sort -u | tr '\n' ' ')"
    printf '%s\n' "${comp_image_env[$c]:-}" | sort -u
    cat "$(component_dir "$c")/image.sh"
  done
  [[ -d $WARREN_WORLD/image ]] && tar -C "$WARREN_WORLD/image" -cf - --sort=name --mtime=@0 .
} | sha256sum | cut -c1-8)
prefix=warren-$sum
echo "$prefix" > "$WARREN_STATE/image"

# The VM image only for a world with VMs: without KVM (an older Mac, a machine with virtualization off),
# Incus can't build one, and container-only worlds still run.
types=container
for h in "${hosts[@]}"; do [[ ${type[$h]} == vm ]] && types="container vm"; done
b=
cleanup() { [[ -n $b ]] && incus delete -f "$b" >/dev/null 2>&1 || true; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
for t in $types; do
  incus image info "$prefix-$t" >/dev/null 2>&1 && continue
  b=build-$sum-$t
  incus delete -f "$b" >/dev/null 2>&1 || true
  incus launch images:debian/13 "$b" -q $([[ $t == vm ]] && echo --vm)
  end=$((SECONDS + $([[ $t == vm ]] && echo 180 || echo 60)))
  until incus exec "$b" -- true 2>/dev/null; do
    ((SECONDS < end)) || { echo "build-images: $b ($t) didn't start in time" >&2; exit 1; }
    sleep 2
  done
  end=$((SECONDS + $([[ $t == vm ]] && echo 45 || echo 30)))
  until incus exec "$b" -- getent hosts deb.debian.org >/dev/null 2>&1; do
    if ((SECONDS >= end)); then
      ip=$(incus list "^$b\$" -f csv -c 4 | awk 'NR==1{print $1}')
      net=$(incus profile show default 2>/dev/null | awk '/^[[:space:]]*network:/ {print $2; exit}')
      br=${net:-incusbr0}
      if [[ -z $ip ]]; then
        echo "build-images: $b got no IPv4 address from Incus (bridge: $br)" >&2
        [[ -n $net ]] || echo "  default profile has no network device: run \`incus admin init\` (docs/install/linux.md)" >&2
      else
        echo "build-images: $b got IP $ip on $br, but can't reach deb.debian.org" >&2
      fi
      if grep -qs '^ENABLED=yes' /etc/ufw/ufw.conf 2>/dev/null; then
        echo "  ufw is enabled: sudo ufw allow in on $br && sudo ufw route allow in on $br && sudo ufw route allow out on $br" >&2
      fi
      if systemctl is-active -q firewalld 2>/dev/null; then
        echo "  firewalld is active: sudo firewall-cmd --zone=trusted --change-interface=$br --permanent && sudo firewall-cmd --reload" >&2
      fi
      if systemctl is-active -q docker 2>/dev/null || [[ -S /var/run/docker.sock ]]; then
        echo "  docker is active (its FORWARD policy can cut Incus off)" >&2
      fi
      echo "  see docs/install/linux.md (Firewalls and Docker)" >&2
      exit 1
    fi
    sleep 2
  done
  incus file push "$lib/base.sh" "$b/tmp/base.sh" -q
  [[ -d $WARREN_WORLD/image ]] && incus file push -r -p "$WARREN_WORLD/image" "$b/tmp/image/" -q
  incus exec "$b" -- env PACKAGES="$packages" sh /tmp/base.sh
  for c in "${comp_images[@]}"; do
    [[ ${comp_image_types[$c]} == *" $t "* ]] || continue
    cenv=()
    while IFS= read -r kv; do [[ -n $kv ]] && cenv+=("$kv"); done < <(printf '%s\n' "${comp_image_env[$c]:-}" | sort -u)
    incus file push "$(component_dir "$c")/image.sh" "$b/tmp/component-image.sh" -q
    incus exec "$b" -- env "${cenv[@]}" sh /tmp/component-image.sh
    incus exec "$b" -- rm -f /tmp/component-image.sh
  done
  incus stop "$b"
  incus publish "$b" --alias "$prefix-$t" --compression none -q
  incus delete "$b"
  b=
done

# Old builds pile up (~1.5 GB a pair, every input change makes one): keep this one and the two newest others.
incus image list -f csv -c luF |
  awk -F, -v keep="$prefix" '$1 ~ /^warren-[0-9a-f]+-(container|vm)$/ { p = substr($1, 1, 15); if (p != keep) print $2 "," p "," $3 }' |
  sort -r | awk -F, '!($2 in r) { r[$2] = ++n } r[$2] > 2 { print $3 }' | xargs -r -n1 incus image delete

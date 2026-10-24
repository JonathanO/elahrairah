#!/usr/bin/env bash
# Create the world described by $WARREN_WORLD (see hosts.sh) in Incus project "warren",
# then take its "base" snapshot for reset.sh.
set -eu
exec </dev/null  # incus reads stdin and can hang without a terminal
lib=$(cd "$(dirname "$0")" && pwd)
. "$lib/hosts.sh"
"$lib/build-images.sh"
image=$(cat "$WARREN_STATE/image")
incus project create warren -c features.images=false -c features.profiles=false -q 2>/dev/null || true

# Private networks: plain layer-2 bridges with no address on the host, so traffic can't route
# around whatever the world puts between them.
for n in $(networks); do
  incus network info "warren-$n" --project default >/dev/null 2>&1 ||
    incus network create "warren-$n" ipv4.address=none ipv6.address=none --project default -q
done

for h in "${hosts[@]}"; do
  args=(-q)
  n=$(opt "$h" network); [[ -n $n ]] && args+=(-n "warren-$n")
  [[ ${type[$h]} == vm ]] && args+=(--vm)
  for kv in ${opts[$h]}; do
    case $kv in
      cpu=*) args+=(-c "limits.cpu=${kv#*=}") ;;
      memory=*) args+=(-c "limits.memory=${kv#*=}") ;;
      config.*=*) args+=(-c "${kv#config.}") ;;
    esac
  done
  incus init "$image-${type[$h]}" "$h" "${args[@]}"
  for kv in ${opts[$h]}; do
    d=${kv%%=*} d=${d#*.}
    case $kv in
      disk.*=*)
        incus storage volume create default "$h-$d" --type=block size="${kv#*=}" -q
        incus config device add "$h" "$d" disk pool=default source="$h-$d" -q ;;
      nic.*=*) incus config device add "$h" "$d" nic network="warren-${kv#*=}" name="$d" -q ;;
    esac
  done
done
for h in "${hosts[@]}"; do incus start "$h"; done

for h in "${hosts[@]}"; do
  "$lib/../../tools/wait-booted" "$h"  # /tmp mounts late in boot
  # Pin the address it got, so worlds can write addresses into config (zones, hosts files).
  # Hosts on a private network get theirs from whatever the world provides there.
  if [[ -z $(opt "$h" network) ]]; then
    ip=$(incus list "^$h\$" -f csv -c 4 | awk 'NR==1{print $1}')
    [[ -n $ip ]] || { echo "$h has no IPv4 address" >&2; exit 1; }
    incus config device override "$h" eth0 ipv4.address="$ip" -q
  fi
  [[ -d $WARREN_WORLD/files ]] && incus file push -r -p "$WARREN_WORLD/files" "$h/tmp/world/" -q
  c=$(opt "$h" component)
  if [[ -n $c ]]; then
    incus file push -r -p "$(component_dir "$c")" "$h/tmp/component/" -q
    env=()
    for kv in ${opts[$h]}; do
      case $kv in cpu=*|memory=*|disk.*|nic.*|config.*|network=*|component=*|ssh=*) ;; *) env+=("$kv") ;; esac
    done
    incus exec "$h" -- env "${env[@]}" sh /tmp/component/install.sh "$h"
  fi
  if [[ -f $WARREN_WORLD/provision.sh ]]; then
    incus file push "$WARREN_WORLD/provision.sh" "$h/tmp/provision.sh" -q
    incus exec "$h" -- sh /tmp/provision.sh "$h"
  fi
  [[ $(opt "$h" ssh) == no ]] || incus exec "$h" -- systemctl enable -q ssh
done

# The learner's key, from the bastion to every host.
for h in "${hosts[@]}"; do [[ $(opt "$h" component) == bastion ]] && bastion=$h; done
if [[ -n ${bastion:-} ]]; then
  incus exec "$bastion" -- su learner -c 'ssh-keygen -q -t ed25519 -N "" -f ~/.ssh/id_ed25519'
  key=$(incus exec "$bastion" -- cat /home/learner/.ssh/id_ed25519.pub)
  for h in "${hosts[@]}"; do
    incus exec "$h" -- su learner -c "mkdir -p ~/.ssh && echo '$key' >> ~/.ssh/authorized_keys"
  done
  [[ -d $WARREN_WORLD/wiki ]] && incus file push -r -p "$WARREN_WORLD/wiki" "$bastion/srv/wiki/" -q
  # Vendor manuals: a component's manual.md.
  for h in "${hosts[@]}"; do
    c=$(opt "$h" component); [[ -n $c ]] || continue
    m=$(component_dir "$c")/manual.md
    [[ -f $m ]] && incus file push -p "$m" "$bastion/srv/wiki/vendor/$c.md" -q
  done
  # The pack's welcome.md (an email: headers, a blank line, the body) in the learner's mailbox.
  w=$WARREN_WORLD/../welcome.md
  if [[ -f $w ]]; then
    { echo "From welcome  $(LC_ALL=C date -u '+%a %b %e %T %Y')"; echo "Date: $(date -R)"; echo "To: learner"
      grep -v '^<!-- ELAHRAIRAH CANARY' "$w" | sed 's/^From />From /'; echo; } |
      incus exec "$bastion" -- sh -c 'cat > /var/mail/learner && chown learner:mail /var/mail/learner && chmod 660 /var/mail/learner'
  fi
  # Instructions for the learner's AI agent: the fair-play default, replaced by the pack's
  # agents.md or with its agents.append.md added.
  a=$WARREN_WORLD/agents.md; [[ -f $a ]] || a=$ELAHRAIRAH/components/bastion/AGENTS.md
  { cat "$a"; [[ -f $WARREN_WORLD/agents.append.md ]] && { echo; cat "$WARREN_WORLD/agents.append.md"; }; } |
    incus exec "$bastion" -- sh -c 'cat > /home/learner/AGENTS.md'
  incus exec "$bastion" -- sh -c 'cd /home/learner && echo @AGENTS.md > CLAUDE.md && chown learner:learner AGENTS.md CLAUDE.md'
  echo "$bastion" > "$WARREN_STATE/bastion"
fi

# Snapshot; that also reboots everything into its provisioned state, in boot order.
"$lib/snapshot.sh"
incus list -f compact -c nstD4

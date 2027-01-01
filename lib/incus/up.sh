#!/usr/bin/env bash
# Create the world described by $WARREN_WORLD (see hosts.sh) in Incus project "warren",
# then take its "base" snapshot for reset.sh.
set -eEu
exec </dev/null  # incus reads stdin and can hang without a terminal
lib=$(cd "$(dirname "$0")" && pwd)
. "$lib/hosts.sh"
for h in "${hosts[@]}"; do
  [[ ${type[$h]} == vm ]] && ! incus info | grep -q '^ *driver:.*qemu' &&
    { echo "this world has VMs ($h), and Incus can't run VMs here: see warren doctor" >&2; exit 1; }
done
# The details go to up.log; the terminal gets a line per step, and the log's end if one fails.
log=$WARREN_STATE/up.log
exec 3>&1 >"$log" 2>&1
say() { echo "$*" >&3; }
trap 'say "failed: the end of $log:"; tail -n 15 "$log" >&3' ERR
say "images (the first build takes a few minutes)"
"$lib/build-images.sh"
image=$(cat "$WARREN_STATE/image")
incus project create warren -c features.images=false -c features.profiles=false -q 2>/dev/null || true

# Private networks: plain layer-2 bridges with no address on the host, so traffic can't route
# around whatever the world puts between them.
for n in $(networks); do
  incus network info "warren-$n" --project default >/dev/null 2>&1 ||
    incus network create "warren-$n" ipv4.address=none ipv6.address=none --project default -q
done

# VMs: free page reporting, so memory the guest frees goes back to the host; and on x86_64, private guest RAM
# (Incus makes it shared memory there, section "mem0", so it's all resident from boot). Other architectures
# have no "mem0" (Arm: QEMU's default RAM, or from Incus 7.3 a shared "mach-virt.ram"); overriding a section
# that isn't there makes an incomplete object and the VM won't start, so they keep Incus's.
qemu_conf='[device "qemu_balloon"]
free-page-reporting = "on"'
if [[ $(incus info | awk '/^ *architectures:/ {getline; print $2; exit}') == x86_64 ]]; then
  qemu_conf='[object "mem0"]
qom-type = "memory-backend-ram"
share = "off"

'"$qemu_conf"
fi
for h in "${hosts[@]}"; do
  args=(-q)
  n=$(opt "$h" network); [[ -n $n ]] && args+=(-n "warren-$n")
  [[ ${type[$h]} == vm ]] && args+=(--vm -c "raw.qemu.conf=$qemu_conf")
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
        : "${storage_pool:=$(pool)}"
        incus storage volume create "$storage_pool" "$h-$d" --type=block size="${kv#*=}" -q
        incus config device add "$h" "$d" disk pool="$storage_pool" source="$h-$d" -q ;;
      nic.*=*) incus config device add "$h" "$d" nic network="warren-${kv#*=}" name="$d" -q ;;
    esac
  done
done
say "creating ${#hosts[@]} hosts"
for h in "${hosts[@]}"; do incus start "$h"; done

for h in "${hosts[@]}"; do
  "$lib/../../tools/wait-booted" "$h"  # /tmp mounts late in boot
  say "  $h"
  # Its own SSH host key: the image's is shared by every host built from it.
  incus exec "$h" -- sh -c 'if [ -d /etc/ssh ]; then rm -f /etc/ssh/ssh_host_*; ssh-keygen -A; fi'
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
      case $kv in cpu=*|memory=*|disk.*|nic.*|config.*|network=*|component=*|ssh=*|expose=*|tier=*|boot=*) ;; *) env+=("$kv") ;; esac
    done
    incus exec "$h" -- env "${env[@]}" sh /tmp/component/install.sh "$h"
    # Host actions (the component's `actions`): http://host-actions:7002/ on this host (a port of its own,
    # so the component can listen on all addresses) is the game's fixed
    # list of things it does to the world from outside (power a host off, on, cycle it).
    if [[ -f $(component_dir "$c")/actions ]]; then
      incus config device add "$h" host-actions proxy bind=instance listen=tcp:127.0.0.81:7002 connect=tcp:127.0.0.1:7002 -q
      incus exec "$h" -- sh -c 'echo "127.0.0.81 host-actions" >> /etc/hosts'
      # Its own token, for the actions that act as this host (chat, settings), and what the component declares.
      mkdir -p "$WARREN_STATE/actions"
      tok=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
      { echo "$tok"; grep -v '^#' "$(component_dir "$c")/actions"; } > "$WARREN_STATE/actions/$h"
      echo "$tok" | incus exec "$h" -- sh -c 'umask 077; cat > /etc/host-actions.token'
    fi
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
  # And every host's key in its known_hosts, as on a managed workstation: no prompts.
  for h in "${hosts[@]}"; do
    [[ $(opt "$h" ssh) == no ]] || incus exec "$h" -- cat /etc/ssh/ssh_host_ed25519_key.pub | awk -v h="$h" '{print h "," h ".incus", $1, $2}'
  done | incus exec "$bastion" -- su learner -c 'cat >> ~/.ssh/known_hosts'
  [[ -d $WARREN_WORLD/wiki ]] && incus file push -r -p "$WARREN_WORLD/wiki" "$bastion/srv/wiki/" -q
  # The way out: http://internet/ on the bastion is the world's side of `warren serve` (chat, the
  # internet, MCP for agents).
  incus config device add "$bastion" internet proxy bind=instance listen=tcp:127.0.0.80:80 connect=tcp:127.0.0.1:7001 -q
  incus exec "$bastion" -- sh -c 'echo "127.0.0.80 internet" >> /etc/hosts'
  # And the way in, for the learner's browser: its web proxy, which warren serve tunnels *.localhost through.
  incus config device add "$bastion" browse proxy listen=tcp:127.0.0.1:7099 connect=tcp:127.0.0.1:8888 -q
  echo '{"mcpServers": {"internet": {"type": "http", "url": "http://internet/mcp"}}}' |
    incus exec "$bastion" -- su learner -c 'cat > ~/.mcp.json'
  echo '{"enabledMcpjsonServers": ["internet"]}' | incus exec "$bastion" -- su learner -c 'mkdir -p ~/.claude && cat > ~/.claude/settings.json'
  # The learner's mailbox: a short intro from warren first (so someone who jumped straight into `warren shell`
  # finds http://localhost:7080/ and the .localhost:7080 URL rule), then the pack's welcome.md if it has one.
  {
    ctime=$(LC_ALL=C date -u '+%a %b %e %T %Y') rdate=$(date -R)
    cat <<MAIL
From warren  $ctime
From: warren
Date: $rdate
To: learner
Subject: Start here: open http://localhost:7080/

Start in your browser at http://localhost:7080/ — it has how to play,
the welcome email with clickable links, the chat, incidents, checks and hints.

Addresses in mail, chat and /srv/wiki (like http://wiki/ or http://internet/)
are in-world addresses: use them as-is with curl or w3m from this bastion.
To open one in your own browser, add .localhost:7080 to the name:
  http://wiki/          -> http://wiki.localhost:7080/
  http://db1:8080/      -> http://db1.port8080.localhost:7080/
  https://www.example/  -> http://www.example.https.localhost:7080/

Read the next email (if there is one) for your welcome from the company.

MAIL
    w=$WARREN_WORLD/../welcome.md
    if [[ -f $w ]]; then
      echo "From welcome  $ctime"; echo "Date: $rdate"; echo "To: learner"
      grep -v '^<!-- ELAHRAIRAH CANARY' "$w" | sed 's/^From />From /'; echo
    fi
  } | incus exec "$bastion" -- sh -c 'cat > /var/mail/learner && chown learner:mail /var/mail/learner && chmod 660 /var/mail/learner'
  # Instructions for the learner's AI agent: the fair-play default, replaced by the pack's
  # agents.md or with its agents.append.md added.
  a=$WARREN_WORLD/agents.md; [[ -f $a ]] || a=$ELAHRAIRAH/components/bastion/AGENTS.md
  { cat "$a"; [[ -f $WARREN_WORLD/agents.append.md ]] && { echo; cat "$WARREN_WORLD/agents.append.md"; }; } |
    incus exec "$bastion" -- sh -c 'cat > /home/learner/AGENTS.md'
  incus exec "$bastion" -- sh -c 'cd /home/learner && echo @AGENTS.md > CLAUDE.md && chown learner:learner AGENTS.md CLAUDE.md'
  echo "$bastion" > "$WARREN_STATE/bastion"
fi

# Web interfaces in the world (expose=<port>:<title>), on the learner's localhost from 7100 up, for the
# game's web page.
: > "$WARREN_STATE/expose"
p=7100
for h in "${hosts[@]}"; do
  for kv in ${opts[$h]}; do
    [[ $kv == expose=* ]] || continue
    kv=${kv#expose=}
    incus config device add "$h" "expose-${kv%%:*}" proxy listen=tcp:127.0.0.1:$p connect=tcp:127.0.0.1:${kv%%:*} -q
    echo "$p $h ${kv#*:}" >> "$WARREN_STATE/expose"
    p=$((p + 1))
  done
done
# The wiki component serves the wiki.
for h in "${hosts[@]}"; do
  [[ $(opt "$h" component) == wiki && -d $WARREN_WORLD/wiki ]] || continue
  incus file push -r -p "$WARREN_WORLD/wiki" "$h/srv/" -q
done

# Vendor manuals, for the internet: a component's manual.md, or for one sold under several names, the
# vendor/<name>.md its <COMPONENT>_VENDOR option picks (default: the name in vendor/default).
rm -rf "$WARREN_STATE/vendor" && mkdir -p "$WARREN_STATE/vendor"
for h in "${hosts[@]}"; do
  c=$(opt "$h" component); [[ -n $c ]] || continue
  d=$(component_dir "$c")
  [[ -f $d/manual.md ]] && cp "$d/manual.md" "$WARREN_STATE/vendor/$c.md"
  if [[ -d $d/vendor ]]; then
    vendor=$(opt "$h" "${c^^}_VENDOR")
    cp "$d/vendor/${vendor:-$(cat "$d/vendor/default")}.md" "$WARREN_STATE/vendor/"
  fi
done

# Kubernetes: the admin kubeconfig and kubectl (pulled from the control plane, so the host needs none)
# for warren's scripts, the pack's world/k8s/up.sh (add-ons, apps; with KUBECONFIG set), and the bastion.
rm -rf "$WARREN_STATE/kubeconfig" "$WARREN_STATE/bin"
if [[ -n $k8s_cp ]]; then
  say "Kubernetes"
  # Just the API first: with K8S_CNI=none, nodes are Ready only once the pack's up.sh installs a CNI.
  k8s_wait api
  incus file pull "$k8s_cp/etc/kubernetes/admin.conf" "$WARREN_STATE/kubeconfig" -q
  mkdir -p "$WARREN_STATE/bin"
  incus file pull "$k8s_cp/usr/bin/kubectl" "$WARREN_STATE/bin/kubectl" -q
  chmod +x "$WARREN_STATE/bin/kubectl"
  [[ -x $WARREN_WORLD/k8s/up.sh ]] && (cd "$WARREN_WORLD/k8s" && PATH="$WARREN_STATE/bin:$PATH" KUBECONFIG=$WARREN_STATE/kubeconfig ./up.sh)
  k8s_wait
  if [[ -n ${bastion:-} ]]; then
    incus file push "$WARREN_STATE/bin/kubectl" "$bastion/usr/local/bin/kubectl" --mode 0755 -q
    incus exec "$bastion" -- su learner -c 'mkdir -p ~/.kube && cat > ~/.kube/config' < "$WARREN_STATE/kubeconfig"
  fi
fi

# Snapshot; that also reboots everything into its provisioned state, in boot order.
say "snapshot, and booting the world"
"$lib/snapshot.sh"
incus list -f compact -c nstD4 >&3

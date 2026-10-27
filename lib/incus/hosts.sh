# Sourced by the Incus world scripts, with WARREN_WORLD set. Reads $WARREN_WORLD/hosts:
#
#   # name   type        options
#   web1     container
#   db1      vm          cpu=2 memory=1GiB disk.data=10GiB
#
# One host per line, in boot order. Options: cpu, memory, disk.<name>=<size> (an extra block disk,
# VMs only, at /dev/disk/by-id/scsi-0QEMU_QEMU_HARDDISK_incus_<name>), network=<net> (eth0 on a private
# network instead of the shared one), nic.<dev>=<net> (an extra NIC on a private network),
# config.<key>=<value> (any Incus instance setting), component=<name>, ssh=no, expose=<port>:<title> (a web
# interface on the game's web page; containers only, _ for a space in the title), tier=standard (only in a
# standard world: WARREN_TIER=standard).
# Private networks are layer-2 bridges named warren-<net>, with no DHCP or routing: the world provides those.
# Anything else is passed to the component's install.sh as an environment variable.
export INCUS_PROJECT=warren
hosts=()
declare -A type=() opts=()
while read -r name t o; do
  [[ -z $name || $name == \#* ]] && continue
  [[ " $o " == *" tier=standard "* && ${WARREN_TIER:-small} != standard ]] && continue
  hosts+=("$name"); type[$name]=$t; opts[$name]=$o
done < "$WARREN_WORLD/hosts"
order="${hosts[*]}"
opt() { local kv; for kv in ${opts[$1]}; do [[ $kv == "$2="* ]] && echo "${kv#*=}"; done; return 0; }
# A component comes from the pack's components/, then the framework's, then the library's.
component_dir() {
  local d
  for d in "$WARREN_WORLD/../components" "$ELAHRAIRAH/components" ${ELAHRAIRAH_LIBRARY:+"$ELAHRAIRAH_LIBRARY/components"}; do
    [[ -d $d/$1 ]] && { (cd "$d/$1" && pwd); return; }
  done
  echo "unknown component: $1" >&2; return 1
}
networks() { local h kv; for h in "${hosts[@]}"; do for kv in ${opts[$h]}; do [[ $kv == network=* || $kv == nic.*=* ]] && echo "${kv#*=}"; done; done | sort -u; }
volumes() { local h kv; for h in "${hosts[@]}"; do for kv in ${opts[$h]}; do [[ $kv == disk.*=* ]] && { kv=${kv#disk.}; echo "$h-${kv%%=*}"; }; done; done; }
# The Kubernetes control plane, if the world has one (component=k8s, K8S_ROLE=control-plane).
k8s_cp=
for h in "${hosts[@]}"; do [[ $(opt "$h" component) == k8s && $(opt "$h" K8S_ROLE) == control-plane ]] && k8s_cp=$h; done
# Wait until the cluster is back: API up, every node and every running pod Ready (with "api", just the API).
k8s_wait() {
  local k=(incus exec "$k8s_cp" -- kubectl --kubeconfig /etc/kubernetes/admin.conf) end=$((SECONDS + 600))
  until "${k[@]}" get --raw /readyz >/dev/null 2>&1; do ((SECONDS < end)) || return 1; sleep 2; done
  [[ ${1:-} == api ]] && return
  "${k[@]}" wait --for=condition=Ready node --all --timeout=600s >/dev/null &&
    "${k[@]}" wait --for=condition=Ready pod -A --all --field-selector=status.phase!=Succeeded --timeout=600s >/dev/null
}

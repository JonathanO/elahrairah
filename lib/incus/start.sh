#!/usr/bin/env bash
# Start the world in boot order, each host fully booted before the next. A host with boot=with-previous
# starts together with the one above it; the group is waited for as a whole.
set -eu
exec </dev/null  # incus reads stdin and can hang without a terminal
lib=$(cd "$(dirname "$0")" && pwd)
. "$lib/hosts.sh"
group=()
start() {
  local err
  if ! err=$(incus start "$1" 2>&1) && [[ $err != *"already running"* ]]; then echo "$1 won't start: $err" >&2; return 1; fi
}
boot() {
  local h p pids=()
  for h in "${group[@]}"; do start "$h" & pids+=($!); done
  for p in "${pids[@]}"; do wait "$p" || exit 1; done
  for h in "${group[@]}"; do "$lib/../../tools/wait-booted" "$h" || true; done
  group=()
}
for h in $order; do
  [[ $(opt "$h" boot) == with-previous || ${#group[@]} == 0 ]] || boot
  group+=("$h")
done
boot
if [[ -n $k8s_cp ]]; then k8s_wait || { echo "the Kubernetes cluster didn't come back" >&2; exit 1; }; fi

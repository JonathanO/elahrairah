#!/usr/bin/env bash
# Set up Incus for elahrairah on Debian (12/13) or Ubuntu (22.04/24.04/26.04), including WSL 2:
# installs Zabbly's Incus packages + btrfs-progs, adds your user to incus-admin, and initializes
# Incus with a 60 GiB btrfs pool and incusbr0 bridge if not already initialized.
set -euo pipefail

[[ $(uname -s) == Linux ]] || { echo "setup-linux.sh: Linux only (see docs/install/)" >&2; exit 1; }
if [[ ! -d /run/systemd/system ]]; then
  echo "setup-linux.sh: systemd is not running (Incus needs it; on WSL, enable systemd=true in /etc/wsl.conf and run wsl --shutdown)" >&2
  exit 1
fi
[[ -r /etc/os-release ]] || { echo "setup-linux.sh: can't read /etc/os-release" >&2; exit 1; }
. /etc/os-release
case ${ID:-} in
  debian|ubuntu) ;;
  *) echo "setup-linux.sh: supports Debian and Ubuntu (this is ${ID:-unknown}); see docs/install/linux.md" >&2; exit 1 ;;
esac

as_root() { if (( EUID == 0 )); then "$@"; else sudo "$@"; fi; }
target=${SUDO_USER:-$(id -un)}
expected_fpr="4EFC590696CB15B87C73A3AD82CC8797C838DCFD"

if ! command -v incus >/dev/null 2>&1; then
  case ${VERSION_CODENAME:-} in
    bookworm|trixie|jammy|noble|resolute) ;;
    *) echo "setup-linux.sh: unsupported suite '${VERSION_CODENAME:-unknown}' for Zabbly Incus; install manually via docs/install/linux.md" >&2; exit 1 ;;
  esac
  echo "==> Installing Zabbly Incus, btrfs-progs, git, and python3"
  as_root apt-get update -qq
  as_root apt-get install -y -qq curl gpg
  key=$(mktemp)
  trap 'rm -f "$key"' EXIT
  curl -fsSL https://pkgs.zabbly.com/key.asc -o "$key"
  fpr=$(gpg --show-keys --with-colons "$key" 2>/dev/null | awk -F: '$1=="fpr"{print $10; exit}')
  if [[ $fpr != "$expected_fpr" ]]; then
    echo "setup-linux.sh: Zabbly key fingerprint mismatch (got ${fpr:-none}, expected $expected_fpr)" >&2
    exit 1
  fi
  as_root mkdir -p /etc/apt/keyrings
  as_root install -m 0644 "$key" /etc/apt/keyrings/zabbly.asc
  arch=$(dpkg --print-architecture)
  as_root tee /etc/apt/sources.list.d/zabbly-incus-stable.sources >/dev/null <<EOF
Enabled: yes
Types: deb
URIs: https://pkgs.zabbly.com/incus/stable
Suites: ${VERSION_CODENAME}
Components: main
Architectures: ${arch}
Signed-By: /etc/apt/keyrings/zabbly.asc
EOF
  as_root apt-get update -qq
  as_root apt-get install -y incus btrfs-progs git python3
else
  echo "==> Incus is already installed ($(incus --version)); checking helper packages"
  need=()
  command -v mkfs.btrfs >/dev/null 2>&1 || need+=(btrfs-progs)
  command -v git >/dev/null 2>&1 || need+=(git)
  command -v python3 >/dev/null 2>&1 || need+=(python3)
  if ((${#need[@]})); then
    as_root apt-get update -qq
    as_root apt-get install -y "${need[@]}"
  fi
fi

if [[ $target != root ]] && [[ " $(id -nG "$target" 2>/dev/null) " != *" incus-admin "* ]]; then
  echo "==> Adding $target to incus-admin"
  as_root usermod -aG incus-admin "$target"
fi

prof=$(as_root incus profile show default --project default 2>/dev/null || true)
if grep -qE '^[[:space:]]*path:[[:space:]]*/[[:space:]]*$' <<<"$prof" &&
   grep -qE '^[[:space:]]*type:[[:space:]]*nic[[:space:]]*$' <<<"$prof"; then
  echo "==> Incus default profile is already configured; leaving it alone"
else
  echo "==> Initializing Incus (60 GiB btrfs pool 'default' and bridge 'incusbr0')"
  as_root incus admin init --preseed <<'EOF'
storage_pools:
- name: default
  driver: btrfs
  config:
    size: 60GiB
networks:
- name: incusbr0
  type: bridge
  config:
    ipv4.address: auto
    ipv6.address: auto
profiles:
- name: default
  devices:
    root:
      path: /
      pool: default
      type: disk
    eth0:
      name: eth0
      network: incusbr0
      type: nic
EOF
fi

echo
echo "Done."
if grep -qs '^ENABLED=yes' /etc/ufw/ufw.conf 2>/dev/null; then
  echo "Note: ufw is enabled. Allow Incus bridge traffic so containers can reach the network:"
  echo "  sudo ufw allow in on incusbr0 && sudo ufw route allow in on incusbr0 && sudo ufw route allow out on incusbr0"
fi
if systemctl is-active -q firewalld 2>/dev/null; then
  echo "Note: firewalld is active. Trust incusbr0:"
  echo "  sudo firewall-cmd --zone=trusted --change-interface=incusbr0 --permanent && sudo firewall-cmd --reload"
fi
if systemctl is-active -q docker 2>/dev/null || [[ -S /var/run/docker.sock ]]; then
  echo "Note: docker is active (its FORWARD policy can cut Incus instances off); see docs/install/linux.md."
fi
if [[ ! -e /dev/kvm ]]; then
  echo "Note: /dev/kvm is missing (container worlds work; VMs/Kubernetes need KVM — see docs/install/)."
fi
echo "Next: ./warren doctor && ./warren up basics"

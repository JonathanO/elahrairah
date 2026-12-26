#!/bin/sh
# image-env: K8S_VERSION K8S_CNI
# Pre-install Kubernetes packages into the VM base image (run once by build-images.sh, reused by every
# node and every `warren up`). Units are left disabled so non-k8s VMs in the same world stay clean;
# install.sh enables them and applies kernel/sysctl settings on k8s nodes, and falls back to this script
# if a node was built without it.
set -eu
V=${K8S_VERSION:-1.36} CNI=${K8S_CNI:-flannel}
export DEBIAN_FRONTEND=noninteractive

apt-get update -qq
apt-get install -y -qq containerd gpg >/dev/null
containerd config default > /etc/containerd/config.toml
# kubelet uses the systemd cgroup driver; Debian's containerd looks for CNI plugins in /usr/lib/cni, CNIs
# install into /opt/cni/bin.
sed -i -e 's/SystemdCgroup = false/SystemdCgroup = true/' -e 's|bin_dir = "/usr/lib/cni"|bin_dir = "/opt/cni/bin"|' /etc/containerd/config.toml
mkdir -p /etc/apt/keyrings
curl -fsSL "https://pkgs.k8s.io/core:/stable:/v$V/deb/Release.key" | gpg --dearmor -o /etc/apt/keyrings/k8s.gpg
echo "deb [signed-by=/etc/apt/keyrings/k8s.gpg] https://pkgs.k8s.io/core:/stable:/v$V/deb/ /" > /etc/apt/sources.list.d/k8s.list
apt-get update -qq
apt-get install -y -qq kubelet kubeadm kubectl >/dev/null
apt-mark hold kubelet kubeadm kubectl >/dev/null
systemctl disable containerd kubelet >/dev/null 2>&1 || true
case $CNI in
  cilium|cilium-l7)
    curl -fsSL "https://github.com/cilium/cilium-cli/releases/download/v0.20.1/cilium-linux-$(dpkg --print-architecture).tar.gz" | tar -xz -C /usr/local/bin ;;
esac
apt-get clean
rm -rf /var/lib/apt/lists/*

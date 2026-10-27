#!/bin/sh
# A Kubernetes node (a VM): containerd, kubelet, kubeadm and kubectl, then `kubeadm init` (K8S_ROLE=control-plane,
# which also installs the CNI) or `kubeadm join` (K8S_ROLE=worker, K8S_CONTROL_PLANE=<host>). Hosts boot in order, so
# put the control plane first. up.sh then waits for the nodes, runs the pack's world/k8s/up.sh and gives the
# bastion kubectl. K8S_MANAGED=yes (at the end) hides the control plane.
set -eu
: "${K8S_ROLE:?K8S_ROLE=control-plane or worker}"
V=${K8S_VERSION:-1.36} CNI=${K8S_CNI:-flannel}
# Every world's cluster is local and throwaway, so a fixed join token is fine.
TOKEN=${K8S_TOKEN:-warren.0123456789abcdef}
export DEBIAN_FRONTEND=noninteractive

printf 'overlay\nbr_netfilter\n' > /etc/modules-load.d/k8s.conf
modprobe overlay; modprobe br_netfilter
printf 'net.ipv4.ip_forward=1\nnet.bridge.bridge-nf-call-iptables=1\n' > /etc/sysctl.d/k8s.conf
sysctl -q --system
apt-get update -qq
apt-get install -y -qq containerd gpg >/dev/null
containerd config default > /etc/containerd/config.toml
# kubelet uses the systemd cgroup driver; Debian's containerd looks for CNI plugins in /usr/lib/cni, CNIs
# install into /opt/cni/bin.
sed -i -e 's/SystemdCgroup = false/SystemdCgroup = true/' -e 's|bin_dir = "/usr/lib/cni"|bin_dir = "/opt/cni/bin"|' /etc/containerd/config.toml
systemctl restart containerd
mkdir -p /etc/apt/keyrings
curl -fsSL "https://pkgs.k8s.io/core:/stable:/v$V/deb/Release.key" | gpg --dearmor -o /etc/apt/keyrings/k8s.gpg
echo "deb [signed-by=/etc/apt/keyrings/k8s.gpg] https://pkgs.k8s.io/core:/stable:/v$V/deb/ /" > /etc/apt/sources.list.d/k8s.list
apt-get update -qq
apt-get install -y -qq kubelet kubeadm kubectl >/dev/null
apt-mark hold kubelet kubeadm kubectl >/dev/null
rm -rf /var/lib/apt/lists/*
# Small VMs: skip kubeadm's CPU and memory minimums.
skip=--ignore-preflight-errors=Mem,NumCPU

if [ "$K8S_ROLE" = worker ]; then
  cp=$(getent ahostsv4 "${K8S_CONTROL_PLANE:?K8S_CONTROL_PLANE=<host>}.incus" | awk 'NR==1 {print $1}')
  kubeadm join "$cp:6443" --token "$TOKEN" --discovery-token-unsafe-skip-ca-verification $skip
  exit 0
fi

# Cilium replaces kube-proxy; K8S_KUBE_PROXY=off for a pack's own CNI that does too.
case $CNI in cilium*) kp=off ;; *) kp=on ;; esac
proxy=; [ "${K8S_KUBE_PROXY:-$kp}" = off ] && proxy=--skip-phases=addon/kube-proxy
kubeadm init --token "$TOKEN" --token-ttl 0 --pod-network-cidr 10.244.0.0/16 $proxy $skip
export KUBECONFIG=/etc/kubernetes/admin.conf
case $CNI in
  flannel) kubectl apply -f https://github.com/flannel-io/flannel/releases/download/v0.28.10/kube-flannel.yml ;;
  calico) kubectl apply -f https://raw.githubusercontent.com/projectcalico/calico/v3.33.0/manifests/calico.yaml ;;
  cilium|cilium-l7)
    curl -fsSL "https://github.com/cilium/cilium-cli/releases/download/v0.20.1/cilium-linux-$(dpkg --print-architecture).tar.gz" | tar -xz -C /usr/local/bin
    # cilium: no L7 proxy (no Envoy), as GKE runs it; cilium-l7: with Envoy.
    l7=; [ "$CNI" = cilium ] && l7="--set l7Proxy=false --set envoy.enabled=false"
    cilium install --version 1.20.1 --set kubeProxyReplacement=true --set k8sServiceHost="$(hostname -I | cut -d' ' -f1)" \
      --set k8sServicePort=6443 --set ipam.mode=kubernetes --set operator.replicas=1 $l7 ;;
  none) ;;  # the pack's world/k8s/up.sh installs one
  *) echo "unknown K8S_CNI: $CNI" >&2; exit 1 ;;
esac

# K8S_MANAGED=yes: the control plane isn't a node, as on a provider's managed service (give the host
# ssh=no and leave it out of the cloud console's instances too). Its kubelet runs the static pods on its own,
# on localhost only, and the node is deleted. The cloud console's CLOUD_K8S shows its version, flags and logs.
if [ "${K8S_MANAGED:-no}" = yes ]; then
  mkdir -p /etc/systemd/system/kubelet.service.d
  printf '[Service]\nEnvironment="KUBELET_KUBECONFIG_ARGS="\n' > /etc/systemd/system/kubelet.service.d/20-managed.conf
  echo 'KUBELET_EXTRA_ARGS=--address=127.0.0.1 --authentication-token-webhook=false --authorization-mode=AlwaysAllow' > /etc/default/kubelet
  systemctl daemon-reload
  systemctl restart kubelet
  kubectl delete node "$(hostname)"
  kubectl -n kube-system delete pod -l tier=control-plane  # their mirrors, now with no node
fi

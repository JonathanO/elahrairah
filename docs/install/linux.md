# Installing on Linux

You need a 64-bit Linux with systemd, sudo, and these steps: Incus from a package, your user allowed to use it, Incus set up with a storage pool and a network, then the code.

Tested: Debian 13 with Incus 7.7 from Zabbly (these steps, word for word, then `warren up` and `warren test`); Ubuntu 22.04 with Incus 7.5 from Zabbly, under WSL (everything, including Kubernetes). Other distributions' own Incus packages should work but haven't been tried; neither has the Incus 6.0 LTS series.

## Quick setup (Debian 12/13 and Ubuntu 22.04–26.04)

```
git clone https://github.com/JonathanO/elahrairah.git
cd elahrairah
./tools/setup-linux.sh
./warren doctor
```

`setup-linux.sh` runs steps 2–4 below (Zabbly's Incus packages with key fingerprint verification, `btrfs-progs`, adding your user to `incus-admin`, and initializing Incus with a 60 GiB btrfs pool if not already configured). If you prefer to run the steps by hand, or are on another distribution, follow them below.

## 1. Check for KVM (for VMs)

Worlds made of containers run anywhere. Worlds with VMs (the standard tier's Kubernetes nodes, and packs that need a real kernel or disk) need hardware virtualization:

```
ls -l /dev/kvm
```

If it's missing, turn on virtualization (Intel VT-x or AMD-V, sometimes called SVM) in your machine's firmware settings, and check the `kvm_intel` or `kvm_amd` module loads (`lsmod | grep kvm`). In a cloud or VM of your own, it needs nested virtualization. `warren doctor` says whether Incus can run VMs once Incus is installed.

## 2. Install Incus

### Debian 12 and 13, Ubuntu 22.04, 24.04 and 26.04: Zabbly's packages (recommended)

The current Incus release, with everything it needs for containers and VMs. As root (`sudo -i`), from [Zabbly's instructions](https://github.com/zabbly/incus):

```
apt-get install -y curl gpg
curl -fsSL https://pkgs.zabbly.com/key.asc | gpg --show-keys --fingerprint
```

Check the fingerprint it prints is `4EFC 5906 96CB 15B8 7C73  A3AD 82CC 8797 C838 DCFD`. Then:

```
mkdir -p /etc/apt/keyrings/
curl -fsSL https://pkgs.zabbly.com/key.asc -o /etc/apt/keyrings/zabbly.asc
cat <<EOF > /etc/apt/sources.list.d/zabbly-incus-stable.sources
Enabled: yes
Types: deb
URIs: https://pkgs.zabbly.com/incus/stable
Suites: $(. /etc/os-release && echo ${VERSION_CODENAME})
Components: main
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/zabbly.asc
EOF
apt-get update
apt-get install -y incus btrfs-progs git python3
exit
```

`btrfs-progs` is for the storage pool in step 4: Incus can't make a btrfs pool without it.

### Other distributions

Incus's [install page](https://linuxcontainers.org/incus/docs/main/installing/) covers each one. In short:

| Distribution | Install | Notes |
|---|---|---|
| Debian 13 (its own) | `sudo apt install incus btrfs-progs git python3` | Incus 6.0 LTS: untested with warren |
| Ubuntu 24.04+ (its own) | `sudo apt install incus qemu-system btrfs-progs git python3` | Incus 6.0 LTS: untested with warren; `qemu-system` is for VMs |
| Fedora | `sudo dnf install incus btrfs-progs git python3`, then `sudo systemctl enable --now incus` | with firewalld, see step 5 |
| Arch | `sudo pacman -S incus btrfs-progs git python`, then `sudo systemctl enable --now incus` | see the [Arch wiki](https://wiki.archlinux.org/title/Incus) for `/etc/subuid` and `/etc/subgid` |

warren also needs bash 4.4 or later (every current distribution has it).

## 3. Let your user use Incus

```
sudo usermod -aG incus-admin $USER
```

Log out and in again (or `newgrp incus-admin` in this terminal) so bare `incus` commands below work; check with `incus list` (no permission error means you're in). `warren` itself picks up the group automatically once you're in it, so you don't need `newgrp` for `./warren`.

Being in `incus-admin` is as good as root on this machine, as for the `docker` group.

## 4. Set Incus up

A new Incus needs a storage pool and a network. warren uses whichever pool the `default` profile's root disk points at, and expects a NIC on a bridge. This sets that up, with a 60 GiB btrfs pool in a file under `/var/lib/incus` (btrfs makes the snapshots behind every reset fast; it only takes up the space it uses):

```
cat <<EOF | incus admin init --preseed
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
```

Only on a new Incus: if you already use Incus and have a pool and bridge in your `default` profile, keep yours. `dir` pools work too, but resets are slower. With a spare disk or partition, a pool on it is faster than a file: see Incus's [storage pages](https://linuxcontainers.org/incus/docs/main/howto/storage_pools/).

Check it works:

```
incus launch images:debian/13 test && sleep 10 && incus exec test -- getent hosts deb.debian.org; incus delete -f test
```

It should print an address. If not, see the next step.

## 5. Firewalls and Docker

Incus runs DHCP and DNS for its instances and routes their traffic out. Some things on the same machine get in the way:

- **Docker** on the same machine sets the kernel's forwarding policy to drop, which cuts Incus instances off. Incus's [firewall page](https://linuxcontainers.org/incus/docs/main/howto/network_bridge_firewalld/) has a section on Docker with the fixes; the simplest is `net.ipv4.conf.all.forwarding=1` in `/etc/sysctl.d/`, so it's set before Docker starts.
- **firewalld** (Fedora's default): `sudo firewall-cmd --zone=trusted --change-interface=incusbr0 --permanent && sudo firewall-cmd --reload`.
- **UFW** dropping by default: `sudo ufw allow in on incusbr0 && sudo ufw route allow in on incusbr0 && sudo ufw route allow out on incusbr0`.

warren's worlds also make bridges of their own (`warren-<net>`) for packs with private networks; those carry no traffic to or from your machine.

## 6. Get the code

Anywhere you like:

```
git clone https://github.com/JonathanO/elahrairah.git
cd elahrairah
./warren doctor
```

Every line should say `ok` (if `ufw`, `firewalld`, or `docker` is active, doctor notes it — see step 5 if networking fails). You don't need `kubectl` installed on the host: `warren` pulls it from the cluster automatically.

Writing packs of your own? Clone [elahrairah-examples](https://github.com/JonathanO/elahrairah-examples) and [elahrairah-library](https://github.com/JonathanO/elahrairah-library) next to it too: see [Writing packs](README.md#writing-packs).

Now [the first run](README.md#first-run). Your browser opens `http://localhost:7000/` on this machine.

# Installing on a Mac

warren and Incus run in a Debian 13 Linux VM managed by [Lima](https://lima-vm.io/). Once the VM is running, you run `./warren` directly from your Mac terminal (`warren` forwards into the VM automatically) and play in your Mac browser (Lima forwards `localhost` ports from the VM to your Mac).

## What you need

- **Apple silicon M3 or later, and macOS 15 or later.** Nested virtualization is required for Incus VMs (Kubernetes and packs with VM hosts).
  - **M1, M2, and Intel Macs are not supported.** Apple only supports nested virtualization on M3+ with macOS 15+, so any world with even one VM host will refuse to start. (Untested: container-only worlds like `basics` without `standard` may run with `--set='.nestedVirtualization=false'`, otherwise use a Linux machine or remote Linux VM.)
- [Homebrew](https://brew.sh/).
- Memory and disk for the VM: defaults in [lima.yaml](lima.yaml) are 4 CPUs, 8 GB RAM, and 100 GB disk (enough for `basics` including `standard`; override with `--cpus=6 --memory=16 --disk=150` on larger Macs or bigger packs).

## 1. Install Lima and get the code

```
brew install lima git
cd ~
git clone https://github.com/JonathanO/elahrairah.git
cd elahrairah
```

Keep the clone inside your Mac home directory: Lima shares `~` with the VM at the same path, so `./warren` finds the same files on both sides, and you can edit files on your Mac with any editor.

Writing packs of your own? Clone [elahrairah-examples](https://github.com/JonathanO/elahrairah-examples) and [elahrairah-library](https://github.com/JonathanO/elahrairah-library) next to it too: see [Writing packs](README.md#writing-packs).

Quit other VM-based tools you don't need while playing (Docker Desktop, Rancher Desktop): they take memory of their own.

## 2. Start the VM

```
limactl start --yes --name=warren docs/install/lima.yaml
```

This downloads Debian 13, installs Zabbly's Incus and `btrfs-progs`, sets up a 60 GiB `btrfs` pool and `incusbr0` bridge, and adds your user to `incus-admin`. The first start takes a few minutes.

**Behind corporate TLS inspection?** Pass your root CA certificate(s) via Lima's `caCerts.files` (otherwise provisioning will fail when `curl` rejects the proxy's cert, which `./warren doctor` will report):

```
limactl start --yes --name=warren --set='.caCerts.files=["/path/to/your-ca.crt"]' docs/install/lima.yaml
```

(Or add `caCerts.files` globally in `~/.lima/_config/override.yaml` so every Lima VM trusts it.)

(If you're trying container-only worlds on an unsupported M1, M2, or Intel Mac, add `--set='.nestedVirtualization=false'`.)

## 3. Check and play

Still in your Mac terminal, in `~/elahrairah`:

```
./warren doctor
./warren up basics
```

`./warren` sees the running Lima `warren` VM and runs inside it automatically (you don't need `limactl shell`, and you don't need `kubectl` installed). Open **`http://localhost:7080/` in your Mac browser**, and `./warren shell` opens the bastion.

World sites open as `http://wiki.localhost:7080/` and so on; if those don't load in Safari, use Chrome or Firefox, which send `*.localhost` to your own machine.

## Living with Lima

- `limactl stop warren` stops the VM and the world in it; `limactl start warren` brings them back. Then `./warren reset` starts the game's page again and resets any stopped hosts.
- `limactl shell warren` opens a shell inside the Linux VM itself if you ever want to run `incus` directly.
- `limactl delete warren` removes the VM and everything in it, Incus included (and added packs: `warren pack add` them again). The clone in your Mac home directory stays.
- `limactl list` shows the VM's status, CPUs, memory, and disk.

## Using Colima instead

If you already use Colima with Incus (`colima start --runtime incus --vm-type vz --nested-virtualization --network-address=false --cpu 6 --memory 16 --disk 150`), `./warren` also detects a running Colima VM and forwards into it automatically (note `--network-address=false` is required so `localhost:7080` is forwarded to the Mac).

# Installing on a Mac

warren and Incus run in a Linux VM that [Colima](https://github.com/abiosoft/colima) makes and manages. You run warren inside that VM, and play in your Mac browser: Colima forwards `localhost` ports from the VM to the Mac.

Tested: an M5 Pro with Colima and Incus; the basics world (containers). Kubernetes and other VM hosts on a Mac haven't been tried yet.

## What you need

- **Apple silicon M3 or later, and macOS 15 or later**, for worlds with VMs (Kubernetes, and packs that need them): only those can run a VM inside Colima's VM. On M1 and M2 Macs (and Intel Macs), only worlds made of containers can run, such as the basics world without `standard` (untried).
- [Homebrew](https://brew.sh/).
- Memory and disk for the VM: about half your Mac's memory (at least 8 GB for VMs), and 100 GB or more of disk. Its disk can be made bigger later, not smaller.

macOS's own bash (3.2) is too old for warren, which is one reason warren runs inside the VM.

## 1. Install Colima and the Incus client

```
brew install colima incus git
```

Colima needs the Incus client on the Mac to set Incus up.

Quit other VM-based tools you don't need while playing (Docker Desktop, Rancher Desktop): they take memory of their own.

## 2. Make the VM

On an M3 or later:

```
colima start --runtime incus --vm-type vz --nested-virtualization --network-address=false --cpu 6 --memory 16 --disk 150
```

On an M1 or M2, leave out `--nested-virtualization` (untried).

What the options do:

| Option | |
|---|---|
| `--runtime incus` | Incus in the VM, set up with a storage pool and a network |
| `--vm-type vz` | Apple's own virtualization, which nested virtualization needs |
| `--nested-virtualization` | VMs inside the VM: Kubernetes nodes and packs' VM hosts |
| `--network-address=false` | **Needed.** Without it, Colima gives an Incus VM its own address and turns off port forwarding, so `localhost:7000` is refused on the Mac. It can't be changed on an existing VM: `colima delete`, then start again |
| `--cpu`, `--memory`, `--disk` | CPUs, GB of memory, GB of disk for the VM; change CPUs and memory later with `colima stop` and `colima start` with new values |

Check Incus answers, from the Mac: `incus list` (an empty table is right). `incus storage list` shows the pool Colima made; with the `dir` driver, resets are slower than with `btrfs` or `zfs`, but work.

## 3. Get the code

On the Mac, in your home directory (Colima shares it with the VM, at the same path):

```
cd ~
git clone https://github.com/JonathanO/elahrairah.git
```

Writing packs of your own? Clone [elahrairah-examples](https://github.com/JonathanO/elahrairah-examples) and [elahrairah-library](https://github.com/JonathanO/elahrairah-library) next to it too: see [Writing packs](README.md#writing-packs).

Edit files on the Mac with anything you like; the VM sees the changes.

## 4. Into the VM

```
colima ssh
cd /Users/<you>/elahrairah
./warren doctor
```

Your Mac home is at the same path in the VM; `~` in the VM is a different home, the VM's own (warren keeps its state there).

Run warren only in the VM. On the Mac itself, the `incus` client reaches Colima's Incus, so some commands seem to work, but others fail quietly (an incident starts and the chat never says anything), and the world can't reach `warren serve`. `warren doctor` on the Mac says so.

Every line should say `ok`, including `incus VMs` on an M3 or later. If `python3` or `git` is missing in the VM: `sudo apt-get install -y python3 git`. `kubectl` is only for some packs (the basics world's `standard` tier is one); install the Linux arm64 one inside the VM from [kubernetes.io](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/) if you'll play them.

## 5. Play

Now [the first run](README.md#first-run), with each terminal a `colima ssh` session: one for `./warren serve`, one to play from. Open **`http://localhost:7000/` in your Mac browser**. World sites open as `http://wiki.localhost:7000/` and so on; if those don't load in Safari, use Chrome or Firefox, which send `*.localhost` to your own machine.

## Living with Colima

- `colima stop` stops the VM and the world in it; `colima start` (no options needed the second time) brings them back. If hosts are stopped or the world looks wrong after that, `./warren reset`.
- `colima delete` removes the VM and everything in it, Incus included (and the packs you added: `pack add` them again). The clone in your home directory stays.
- If `localhost:7000` is refused on the Mac while `warren serve` is running in the VM, the VM was probably made without `--network-address=false`: `colima delete` and start again with it.
- `colima status` shows the VM's settings; `colima list` its CPUs, memory and disk.

# Installing on Windows

warren and Incus run in Linux under WSL 2 (Windows Subsystem for Linux). You play in your Windows browser: WSL passes `localhost` through.

Tested: Windows 11 with WSL 2, Ubuntu 22.04 and Incus 7.5 from Zabbly, mirrored networking; every world, including Kubernetes.

## What you need

- **Windows 11** for worlds with VMs (Kubernetes, and packs that need them): WSL 2 only has nested virtualization there. On Windows 10, only worlds made of containers can run (untried).
- Virtualization turned on in your PC's firmware settings (Intel VT-x or AMD-V/SVM). WSL 2 needs it anyway; Task Manager shows "Virtualization: Enabled" under Performance, CPU.
- Memory: WSL 2 gets half your PC's memory unless you say otherwise. Half of 16 GB runs every basics world.

## 1. Install WSL and Ubuntu

In PowerShell (as administrator for the first command, if WSL isn't installed yet):

```
wsl --install -d Ubuntu-24.04
wsl --update
```

Restart if it asks. Open Ubuntu from the Start menu and create your Linux user when it asks.

Ubuntu 24.04 is the current release; 22.04 is what's been tested; Debian 13 works too (`wsl --install -d Debian`). Check it's WSL 2, not WSL 1: `wsl -l -v` in PowerShell shows `VERSION 2`.

## 2. Configure WSL

**In Windows**, create or edit `%UserProfile%\.wslconfig` (for example `C:\Users\you\.wslconfig`; WSL Settings in the Start menu edits the same things):

```
[wsl2]
nestedVirtualization=true
# memory=12GB            # optional: more than the default half, for big packs
# networkingMode=mirrored   # optional: what's been tested; the default (NAT) also passes localhost through

[experimental]
autoMemoryReclaim=gradual
```

`nestedVirtualization` lets Incus run VMs inside WSL (it's the default on Windows 11; this makes sure). `autoMemoryReclaim=gradual` gives memory the world's VMs free back to Windows.

**In Ubuntu**, check systemd is on (Incus needs it). `/etc/wsl.conf` should have:

```
[boot]
systemd=true
```

Recent Ubuntu images have it already. If you added it, or changed `.wslconfig`, restart WSL from PowerShell:

```
wsl --shutdown
```

and open Ubuntu again. Check: `systemctl is-system-running` says `running` or `degraded`, and `ls -l /dev/kvm` shows a device (no `/dev/kvm`: no VMs, see above).

## 3. Install and set up Incus, inside Ubuntu

Follow the [Linux guide](linux.md) from step 2 to step 5, in your Ubuntu terminal: Zabbly's packages, your user in `incus-admin`, and the storage pool and network.

Two things are different on WSL:

- **Logging in again** after `usermod`: close every Ubuntu window and run `wsl --shutdown` in PowerShell, then open Ubuntu again (or `newgrp incus-admin` for bare `incus` commands; `./warren` picks up the group automatically).
- **Docker**: if you use Docker (Desktop, or Engine inside Ubuntu) and the test container in step 4 of the Linux guide can't reach the network, try the Docker fixes in its step 5 first.

## 4. Get the code, in Linux

Clone into your Linux home directory, not onto a Windows drive (`/mnt/c/...`): there, Windows's git may convert line endings and break the scripts, file permissions are lost, and everything is slower.

```
cd ~
git clone https://github.com/JonathanO/elahrairah.git
cd elahrairah
./warren doctor
```

Every line should say `ok` (`kubectl` is only for some packs; install the Linux one inside Ubuntu from [kubernetes.io](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/) if you'll play them).

Writing packs of your own? Clone [elahrairah-examples](https://github.com/JonathanO/elahrairah-examples) and [elahrairah-library](https://github.com/JonathanO/elahrairah-library) next to it too: see [Writing packs](README.md#writing-packs).

To edit files from Windows, open `\\wsl.localhost\Ubuntu-24.04\home\<you>` in Explorer, or `code .` in Ubuntu for VS Code.

## 5. Play

Now [the first run](README.md#first-run), in an Ubuntu terminal (Windows Terminal makes tabs easy). Open **`http://localhost:7000/` in your Windows browser**. World sites open as `http://wiki.localhost:7000/` and so on, in Edge, Chrome or Firefox.

## Living with WSL

- **Keep an Ubuntu window open** while you play. WSL stops a distribution that nothing is using after a while, and the world stops with it.
- **After Windows restarts**, open Ubuntu: Incus starts with it. If hosts are stopped or the world looks wrong, `./warren reset` (it also starts the game's page again).
- **Disk**: Ubuntu's virtual disk grows as images and worlds are built, and doesn't shrink by itself when they're deleted. `./warren down` removes the world; Incus keeps the last few images for the next `up`.
- **Memory**: `wsl --shutdown` gives all of WSL's memory back to Windows (and stops the world).

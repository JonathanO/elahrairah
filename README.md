# elahrairah

A framework for break-fix incidents for platform engineers. Each incident runs in a real world on your machine (Incus VMs and containers, optionally Kubernetes on them): colleagues tell you in chat that something's broken, and you get a bastion and a live system to fix. `warren check` grades the live world.

Early days: a shell runner, on Linux, WSL or a Mac (in a Linux VM).

- [elahrairah-library](../elahrairah-library): reusable components for worlds (the Efrafa log box, more to come).
- [elahrairah-examples](../elahrairah-examples): simple scenarios to start from.

## Needs

- Incus, with your user in `incus-admin`. On WSL: `nestedVirtualization=true`, systemd, the Zabbly packages. A storage pool with room for the pack's world.
- On a Mac: Incus in a Linux VM, with warren run inside it (see below).
- For Kubernetes scenarios: room for the nodes (VMs, 1–1.5 GiB each) and whatever the pack's cluster setup needs on your machine (often `kubectl`).

### On a Mac

Colima runs Incus in a Linux VM. warren runs in that VM (macOS's own bash is too old), and your browser on the Mac reaches `warren serve` through ports Lima forwards from the VM to the Mac's localhost. VMs inside it need Apple silicon M3 or later and macOS 15 or later; on older Macs only worlds made of containers run. Tried so far on an M5 Pro with basics.

```
brew install colima
colima start --runtime incus --vm-type vz --nested-virtualization --network-address=false --cpu 6 --memory 16 --disk 150
```

`--network-address=false` matters: for Incus, Colima otherwise gives the VM its own address and turns off all port forwarding, so `localhost:7000` is refused on the Mac. It can't be turned off on an existing VM: `colima delete` and start again.

Clone this repo, elahrairah-examples and elahrairah-library side by side in your home directory on the Mac (the VM sees it at the same path), then `colima ssh`, `cd` to the clone and carry on below. Run `warren serve` in one `colima ssh` terminal and play in another.

## Use

```
./warren doctor        # what's missing
./warren up            # the examples' world; `warren up <pack> standard` adds Kubernetes
./warren serve         # the game's web page, http://localhost:7000: start there
```

Or from the terminal:

```
./warren list
./warren start 1         # incident 1 from the list; then watch the chat (`warren chat` shows it again)
./warren shell           # you're on the bastion; the wiki is in /srv/wiki, your mail in `mail`
./warren hint
./warren check
./warren down
```

Packs come from `ELAHRAIRAH_PACKS` (colon-separated; default `../elahrairah-examples`) and from `warren pack add`, components from the pack's `components/`, the framework's, then `ELAHRAIRAH_LIBRARY` (default `../elahrairah-library`). A built pack carries its library components, so it needs neither checkout.

Given a pack as a `.warren` file or a link to one: `./warren pack add basics.warren` (or `https://…/basics.warren`), then `./warren up basics`.

If you use an AI agent, point it at the bastion, not a pack's checkout.

## Writing scenarios

`docs/authoring.md` walks through writing a pack, from the world to a tested incident, and what makes one worth playing; `docs/design.md` is the reference for the world and challenge formats. `./warren test <id>` proves the check fails on the broken world and passes after the reference fix.

To hand a pack to learners, `./warren pack build <pack>` writes it as one `.warren` file, with the library components its world uses, so learners need only elahrairah: the world and each incident's title in the clear, everything else about an incident (break, check, chat, hints, postmortem) scrambled, and no solutions. Scrambled, not encrypted: it keeps answers out of sight and out of a grep or an agent's reach, but a determined learner can still read anything `warren` runs on their machine.

## Licence

Copyright 2026 Jonathan Oddy. Apache License 2.0: see `LICENSE`.

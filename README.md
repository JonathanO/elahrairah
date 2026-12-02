# elahrairah

A framework for break-fix incidents for platform engineers. Each incident runs in a real world on your machine (Incus VMs and containers, optionally Kubernetes on them): colleagues tell you in chat that something's broken, and you get a bastion and a live system to fix. `warren check` grades the live world.

Early days: a shell runner, on Linux, WSL or a Mac (in a Linux VM).

- [elahrairah-library](https://github.com/JonathanO/elahrairah-library): components a world can include: the appliances and services a company buys or runs, configured per world, some with faults a scenario can switch on.
- [elahrairah-examples](https://github.com/JonathanO/elahrairah-examples): simple scenarios to start from.

## Install

Incus runs worlds, and Incus runs on Linux, so on Windows and a Mac it goes in a Linux VM. Step by step:

- [Linux](docs/install/linux.md)
- [Windows](docs/install/windows.md) (WSL 2)
- [Mac](docs/install/mac.md) (Colima)

[docs/install/README.md](docs/install/README.md) has what you need, the first run, updating, and what to do when something's wrong.

## Use

```
./warren doctor        # what's missing
./warren pack add https://github.com/JonathanO/elahrairah-examples/releases/latest/download/basics.warren
./warren up basics     # the examples' world; `warren up basics standard` adds Kubernetes
./warren shell         # your workstation in the world, the bastion
```

`up` also starts the game's web page, http://localhost:7000/: start there, for how to play, the incidents, the chat, checks and hints. (It's `warren serve`, run in the background; `warren down` stops it.) `./warren help` lists the same things for the terminal.

`warren pack add` takes a built pack (a `.warren` file, or a link to one) and installs it; a built pack carries its library components, so it needs nothing but this repo. Packs also come from checkouts: `ELAHRAIRAH_PACKS` (colon-separated; default `../elahrairah-examples`), with components from the pack's `components/`, the framework's, then `ELAHRAIRAH_LIBRARY` (default `../elahrairah-library`). That's the way for pack authors, who need the source.

If you use an AI agent, point it at the bastion, not a pack's checkout.

## Writing scenarios

`docs/authoring.md` walks through writing a pack, from the world to a tested incident, and what makes one worth playing; `docs/design.md` is the reference for the world and challenge formats. `./warren test <id>` proves the check fails on the broken world and passes after the reference fix.

To hand a pack to learners, `./warren pack build <pack>` writes it as one `.warren` file, with the library components its world uses, so learners need only elahrairah: the world and each incident's title in the clear, everything else about an incident (break, check, chat, hints, postmortem) scrambled, and no solutions. Scrambled, not encrypted: it keeps answers out of sight and out of a grep or an agent's reach, but a determined learner can still read anything `warren` runs on their machine.

## Licence

Copyright 2026 Jonathan Oddy. Apache License 2.0: see `LICENSE`.

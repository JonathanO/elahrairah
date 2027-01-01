# elahrairah

Break-fix incident training for platform engineers. Each scenario pack runs a small company's infrastructure locally in Incus VMs and containers (optionally with Kubernetes): colleagues tell you in chat that something's broken, you log in to a bastion to diagnose and fix it, and `warren` grades the live system.

You can create and share your own scenario packs and components — see [Writing scenarios](#writing-scenarios).

## Install

Incus runs worlds, and Incus runs on Linux, so on Windows and a Mac it goes in a Linux VM. Step by step:

- [Linux](docs/install/linux.md)
- [Windows](docs/install/windows.md) (WSL 2)
- [Mac](docs/install/mac.md) (Lima)

[docs/install/README.md](docs/install/README.md) has what you need, the first run, updating, and what to do when something's wrong.

## Use

Scenarios live in **packs** (a world plus its incidents): install any `.warren` pack with `warren pack add`, or write your own. To try the `basics` starter pack from [elahrairah-examples](https://github.com/JonathanO/elahrairah-examples):

```
./warren doctor        # what's missing
./warren up basics     # fetches the basics pack from elahrairah-examples if needed; add `standard` for Kubernetes (needs more memory!)
./warren shell         # your workstation in the world, the bastion
```

`up` also starts the game's web page, http://localhost:7080/: start there, for how to play, the incidents, the chat, checks and hints. (It's `warren serve`, run in the background; `warren down` stops it.) `./warren help` lists the same things for the terminal.

For any other pack, `./warren pack add <file|url>` installs a built `.warren` pack (carrying its library components, so it needs nothing but this repo), then `./warren up <pack>` starts its world. Packs also come from checkouts: `ELAHRAIRAH_PACKS` (colon-separated; default `../elahrairah-examples`), with components from the pack's `components/`, the framework's, then `ELAHRAIRAH_LIBRARY` (default `../elahrairah-library`). That's the way for pack authors, who need the source.

If you use an AI agent, point it at the bastion, not a pack's checkout.

## Writing scenarios

- [elahrairah-library](https://github.com/JonathanO/elahrairah-library): components a world can include — the appliances and services a company buys or runs, configured per world, some with faults a scenario can switch on.
- [elahrairah-examples](https://github.com/JonathanO/elahrairah-examples): a starter scenario pack (`basics`) to try out, and to learn the format from.

[docs/authoring.md](docs/authoring.md) walks through writing a pack, from the world to a tested incident, and what makes one worth playing; [docs/design.md](docs/design.md) is the reference for the world and challenge formats. `./warren test <id>` proves the check fails on the broken world and passes after the reference fix.

To hand a pack to learners, `./warren pack build <pack>` writes it as one `.warren` file, with the library components its world uses, so learners need only elahrairah: the world and each incident's title in the clear, everything else about an incident (break, check, chat, hints, postmortem) scrambled, and no solutions. Scrambled, not encrypted: it keeps answers out of sight and out of a grep or an agent's reach, but a determined learner can still read anything `warren` runs on their machine.

## Licence

Copyright 2026 Jonathan Oddy. Apache License 2.0: see `LICENSE`.

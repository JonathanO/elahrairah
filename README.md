# elahrairah

A framework for break-fix incidents for platform engineers. Each incident runs in a real world on your machine (Incus VMs and containers, optionally Kubernetes on them): colleagues tell you in chat that something's broken, and you get a bastion and a live system to fix. `warren check` grades the live world.

Early days: a shell runner, Linux (or WSL) only.

- [elahrairah-library](../elahrairah-library): reusable components for worlds (the Efrafa log box, more to come).
- [elahrairah-examples](../elahrairah-examples): simple scenarios to start from.

## Needs

- Incus, with your user in `incus-admin`. On WSL: `nestedVirtualization=true`, systemd, the Zabbly packages. A storage pool with room for the pack's world.
- For Kubernetes scenarios: room for the nodes (VMs, 1–1.5 GiB each) and whatever the pack's cluster setup needs on your machine (often `kubectl`). Packs still on kind also need Docker and [kind](https://kind.sigs.k8s.io/).

## Use

```
./warren doctor        # what's missing
./warren up            # the examples' world; `warren up <pack> standard` adds Kubernetes
./warren serve         # the game's web page, http://localhost:7000: start there
```

Or from the terminal:

```
./warren list
./warren start web-down  # then watch the chat; `warren chat` shows it again
./warren shell           # you're on the bastion; the wiki is in /srv/wiki, your mail in `mail`
./warren hint
./warren check
./warren down
```

Packs come from `ELAHRAIRAH_PACKS` (colon-separated; default `../elahrairah-examples`), components from the pack's `components/`, then `ELAHRAIRAH_LIBRARY` (default `../elahrairah-library`).

If you use an AI agent, point it at the bastion, not a pack's checkout.

## Writing scenarios

See `docs/design.md` for the world and challenge formats. `./warren test <id>` proves the check fails on the broken world and passes after the reference fix.

## Licence

Copyright 2026 Jonathan Oddy. Apache License 2.0: see `LICENSE`.

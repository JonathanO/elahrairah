# elahrairah

A framework for break-fix incidents for platform engineers. Each incident runs in a real world on your machine (Incus VMs and containers, optionally a kind cluster): you get a briefing, a bastion, and a live system to fix. `warren check` grades the live world.

Early days: a shell runner, Linux (or WSL) only.

- [elahrairah-library](../elahrairah-library): reusable components for worlds (the Efrafa log box, more to come).
- [elahrairah-examples](../elahrairah-examples): simple scenarios to start from.

## Needs

- Incus, with your user in `incus-admin`. On WSL: `nestedVirtualization=true`, systemd, the Zabbly packages. A storage pool with room for the pack's world.
- For Kubernetes scenarios: Docker, [kind](https://kind.sigs.k8s.io/), `kubectl`, and whatever the pack's cluster needs.

## Use

```
./warren up            # the examples' world; `warren up <pack> standard` adds Kubernetes
./warren list
./warren start web-down
./warren shell         # you're on the bastion; the wiki is in /srv/wiki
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

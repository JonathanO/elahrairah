# Design notes

Status: early design. Nothing here is final until the open questions are resolved.

## Goal

A framework for hands-on break-fix incidents for platform engineers, from juniors to seniors who want a serious challenge. Not tied to any employer.

The value is in the **scenarios**, not the platform. Plenty of tools can run "a multi-host lab with a check script". Few have hard, realistic incidents with grading that resists cheap fixes. The framework exists so that writing those is cheap.

## Repos

- **elahrairah** (this): the runner, building and resetting worlds, the challenge contract, `warren test`, a few built-in components (the bastion).
- **elahrairah-library**: reusable, configurable components a world can include: the log box (Efrafa Labs Agentic Blockchain), and later a CDN, load balancer, forge. Advanced ones emulate a subset of a real vendor system, and expose behaviour for scenario authors to configure (and to switch on from `break`). A web UI for them would be nice, not essential.
- **elahrairah-examples**: very simple scenarios that show how to use it. Not the exciting war stories.
- **Scenario packs**: anyone's repos, with their own worlds and scenarios.
- **Naming:** the framework is Watership Down themed (elahrairah, warren, Efrafa). Each pack has its own theme for its company, characters and story. Library components keep their framework names inside a pack's world.

## Worlds

A pack has one world: a small company that its scenarios are incidents in, one at a time.

- Standalone worlds give the answer away by their shape (a world built around one service says the problem is that service). In a shared world, every scenario sees the same hosts and services.
- Briefings describe symptoms only. Every host carries normal background noise, so the faulty part doesn't stand out.
- The world resets to its base snapshot between incidents.
- **Tiers**: *small* (Incus hosts) and *standard* (plus a kind cluster). Each scenario declares the smallest tier that still hides its shape.
- Later: campaign mode, several incidents at once.

Pack layout:

```
<pack>/
  world/
    hosts              # one host per line, boot order: name, vm|container, options
    image/image.sh     # optional: extra image setup (packages, units); runs from image/
    files/             # optional: pushed to /tmp/world on every host
    provision.sh       # optional: first boot of each host, `provision.sh <name>`
    wiki/              # optional: the in-world wiki, on the bastion in /srv/wiki
    agents.md          # optional: replaces the learner's AI agent instructions (default: components/bastion/AGENTS.md)
    agents.append.md   # optional: or added to the end of the default
    kind/              # optional (standard tier): kind.yaml, and up.sh to set the cluster up
  components/          # optional: the pack's own components
  <challenge>/...
```

`hosts` options: `cpu`, `memory`, `disk.<name>=<size>` (extra block disk on a VM), `network=<net>` (eth0 on a private network) and `nic.<dev>=<net>` (an extra NIC on one), `config.<key>=<value>` (any Incus instance setting), `component=<name>` (from the pack's `components/`, the framework's or the library's, first match), `ssh=no`; anything else is passed to the component's `install.sh` as an environment variable. A component is a directory with `install.sh`, an optional `packages` list and an optional `manual.md` (the vendor's manual, in the wiki under `vendor/`). Images are built once per distinct set of inputs (base, component packages, `image/`), named by their hash. Private networks are layer-2 bridges (`warren-<net>`) with no address on the host, so the only way across is through the world's own hosts (a router, a firewall).

`warren up` builds the images, creates every host, runs each host's component and `provision.sh`, pins each host's IPv4 address, gives the bastion's learner key to every host, and snapshots the lot (VM data disks too). `warren reset` restores the snapshot and boots in `hosts` order; the kind cluster is recreated.

## Runtimes

Pick the cheapest runtime in which the failure is still real. Only fake what the challenge isn't teaching.

| Runtime | Use for | Notes |
|---|---|---|
| `incus` | Hosts | VMs where the kernel, disks or console must be real, containers for the rest, in one Incus project (`warren`). Container disk quotas are not faithful, so use VMs when a disk's size matters. Native Linux: one package. WSL: `nestedVirtualization=true`, systemd, Zabbly packages. Size the storage pool for your worlds: a full pool pauses VMs (QEMU stops on write errors) and Incus shows them as ERROR. Mount VM data disks with `discard` so deleted files give space back. |
| `kind` | Kubernetes | Real k8s, locally, free. kind over k3d: closer to upstream and more widely tested. |
| `compose` | Not yet | For a zero-setup first example, if Incus on WSL proves too much of a barrier. Second class for real scenarios. |
| `aws` | Things only AWS does for real: IAM, SGs/VPC, IMDS, EBS, EC2 serial console | Learner's own account. Ephemeral per session. Self-managed k8s (k3s on EC2), **not EKS**. Not built. |

Dropped: browser runtime (publish selected challenges to iximiuz Labs / Killercoda if zero-install is wanted). AWS emulators (Moto/LocalStack don't enforce IAM or networking; LocalStack also needs an auth token and is non-commercial-only since March 2026).

### AWS cost safety

Real AWS on a stranger's account means leftovers are the main risk.

- TTL tag on every resource, scheduled Lambda reaper (Always Free).
- AWS Budgets alarm as backstop.
- No NAT Gateway (~$33/mo idle): public subnets or a NAT instance.
- No ALB/NLB unless the challenge needs one.
- `t4g.small` nodes; a 3-node k3s session is roughly $0.25 for 3 hours.
- Docs say plainly that this track costs money.

## Challenge contract

```
<pack>/<id>/
  challenge.toml       # title, level (junior|mid|senior), tier (small|standard)
  briefing.md          # the boss's email: symptoms only
  break                # starts the incident
  trigger              # optional: blocks until the incident shows; then the briefing is delivered
  check                # grades the live world from the host; exit 0 = pass, text report
  hints/1.md 2.md…     # static, in order
  solution/solve.sh    # reference fix
  solution/wrong/*.sh  # optional: known wrong fixes (symptom patches); the check must fail after each
  postmortem.md        # root cause and contributing factors
```

- Scripts run from the challenge directory with `WARREN_WORLD` (the pack's world), `WARREN_TOOLS` (`tools/`, e.g. `console-probe.py`) and `INCUS_PROJECT` set.
- `warren start <id>` resets the world, runs `break`, waits for `trigger` and shows the briefing; `warren check`, `hint`, `solve`. `warren test <id>` resets, breaks, asserts the incident shows and `check` fails, solves, asserts it passes: every scenario gets CI for free. `--wrong` also applies each known wrong fix to a freshly broken world and asserts the check rejects it, so the grading provably resists the cheap fixes. Where the test expects failure it sets `WARREN_FAIL_FAST=1`, and a long check may stop at its first failed probe. This is the main extensibility feature.
- A good `break` doesn't plant the fault; it changes something outside the world's own mess that wakes a latent one (a vendor update, growth, a new automation). Then the base world never contains the fix, and the visible mess doesn't say which incident is running.
- Checks enforce the business constraints the briefing states (if the briefing says the service must stay up, restarting it every few minutes isn't a fix). They run on the host for now (a grader container later) and print text; JSON when a CLI needs it.
- Later, with the first scenario that needs each: two kinds (`fix`, and `diagnose` for faults whose real fix is too big for a session: the learner submits a reproduction and structured answers), hint triggers, per-run randomisation.
- Packs are git repos. No registry. Format maps closely onto Killercoda / iximiuz layouts, so exporting stays cheap. TOML, not YAML (`serde_yaml` is archived).

## Access and realism

- Learners enter via the **bastion** (`warren shell`), with ssh keys to every host. They never use the host.
- Out-of-band console via a simulated **BMC** on a separate management network, to be discovered from the wiki. Real `login:` prompt, no autologin, no open root shells. Not built: on Incus the console exists (`incus console`), but giving the learner it without full Incus control is open.
- Can't prevent `incus exec` on the learner's own machine; detect and report it later.
- Bastion records shell history (feeds hints, postmortem timeline). Not built.

## Release path

Fixing application code is a valid solution, as long as the learner has an easy, realistic way to build and ship it. Worlds include a **forge** (library component, later Forgejo: git hosting, registry, Actions). Upgrading is never the intended fix: scenarios don't pin known-buggy upstream versions. Bugs live in in-world code, or in current upstream versions rebuilt with the bug reintroduced.

## LLMs (optional, bring your own key)

Every challenge must be completable without one. One OpenAI-compatible client covers hosted and local models.

1. Postmortem grading against `postmortem.md`. The check proves the fix works; this proves understanding.
2. Adaptive hints, layered on static ones (below).
3. NPC colleagues in an incident channel (the boss above all, pushing for the quick fix).
4. Later, maybe: free-form chaos agent. Hard to grade.

## Hints

Static hints are the baseline: deterministic, offline, tested in CI. Later, optional triggers in front matter: time elapsed, a world signal, a shell-history pattern. Ordered; asked for, never pushed. With an LLM configured, the hint giver sees shell history, check results, the static hints and the solution, and nudges Socratically; it never hands out a step the static hints don't reach yet.

## Learners using AI

Assume learners have an LLM, possibly an agent with a shell in the bastion. Can't prevent it; design for it. No rule for or against using it: learners choose.

- **Randomise per run** (which host, which variant, sizes, names, timing), so a memorised or published answer doesn't apply directly.
- **Plant red herrings that match LLM priors.**
- **Lean on what agents are bad at**: waiting for an intermittent fault, discovering access paths, misleading evidence, resisting the obvious fix.
- **Calibrate difficulty with agents**: run one against every scenario in CI and publish its solve rate and time.
- **Score understanding**: postmortem and diagnose answers, not just a passing check.

Accidental spoilers (a learner's agent reading the answer when they wanted to solve it):

- The world contains only in-world files; nothing from a pack is mounted in. Checks run from outside.
- The learner and their agent work in the bastion, not the checkout.
- `AGENTS.md` in each pack (template in `docs/AGENTS.template.md`) tells agents not to read breaks, checks, hints, solutions, postmortems or history when helping someone solve.
- In the world, `~/AGENTS.md` on the bastion (and a `CLAUDE.md` pointing at it) gives the learner's agent the fair-play rules: work from inside the world, don't hunt for answers, let the learner lead. A pack can replace it (`world/agents.md`) or add to it (`world/agents.append.md`), persona included; it's in plain sight and the motd points at it. A persona sets tone only: it must never make the agent less capable or hide what it finds.
- A bastion image with the agent CLIs baked in. Never mount the host's `~/.claude` or `~/.codex`.
- A canary GUID in every spoiler file, for training-data filters that honour it. No encryption: it makes diffs too annoying, and write-ups leak anyway. The durable defence is that knowing the answer isn't enough.

Prior art (agent evaluation, not human training): Microsoft AIOpsLab, IBM ITBench.

## Existing tools considered

| Tool | Why not the foundation |
|---|---|
| iximiuz Labs | Closest fit (real microVMs, multi-machine, checks, hints). Closed, hosted, some authoring is Pro. Good distribution target. |
| Killercoda | Hosted, closed, fixed backend images. Good distribution target. |
| KYPO / CyberRangeCZ | OpenStack-heavy, security/flag oriented. |
| pwn.college DOJO | Single container per learner, flag based. |
| Educates | Guided workshops on k8s, not break-fix. |
| CTFd + instancers | Flag grading, not live-state checks. |
| Containerlab / Kathará | Topology only. |

## Implementation

- Shell runner now. A Rust CLI after ~5 scenarios, once the contract has survived real use.

## Todo

- **Remote packs.** Pull a pack and its dependencies from remote sources. The library is one source of components, not the only one: packs and third-party repos can provide them too. Today components come from the pack's `components/`, the framework's, then `$ELAHRAIRAH_LIBRARY`.
- **Web entrypoint**, alongside the bastion (always there): a reverse proxy in the world, so it sees the world's DNS and outages. It serves the company wiki (the pack's `world/wiki/` markdown rendered to HTML) and every registered web interface: a component declares one (port, title), and so can a world's own app (a `hosts` option, e.g. `web=80:Helpdesk`).
- **Host actions for components**: a component can ask the host to act on the world, from a fixed list (power a host off, on, or cycle it), carried out by the game server. Needed for the library's PDU; never a general way out of the world.
- **Chat**, from the web and the terminal. This is how a scenario tells the learner something is broken (the briefing arrives when `trigger` fires), and where NPC colleagues (see LLMs) talk.

## Open questions

1. Final name.
2. Faster kind reset (it recreates the cluster, ~4 min).
3. Bastion access to the kind cluster (today Kubernetes scenarios are worked from the host).
4. Learner console access on Incus without full Incus control.

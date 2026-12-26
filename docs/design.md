# Design notes

Status: early design. Nothing here is final until the open questions are resolved.

## Goal

A framework for hands-on break-fix incidents for platform engineers, from juniors to seniors who want a serious challenge. Not tied to any employer.

The value is in the **scenarios**, not the platform. Plenty of tools can run "a multi-host lab with a check script". Few have hard, realistic incidents with grading that resists cheap fixes. The framework exists so that writing those is cheap.

## Repos

- **elahrairah** (this): the runner, building and resetting worlds, the challenge contract, `warren test`, a few built-in components (the bastion, Kubernetes nodes).
- **elahrairah-library**: reusable, configurable components a world can include: the log box (Efrafa Labs Agentic Blockchain), a remote power strip (Kehaar PDU), and later a CDN, load balancer, forge. Advanced ones emulate a subset of a real vendor system, and expose behaviour for scenario authors to configure (and to switch on from `break`). A web UI for them would be nice, not essential.
- **elahrairah-examples**: very simple scenarios that show how to use it. Not the exciting war stories.
- **Scenario packs**: anyone's repos, with their own worlds and scenarios.
- **Naming:** the framework is Watership Down themed (elahrairah, warren, Efrafa). Each pack has its own theme for its company, characters and story. Library components keep their framework names inside a pack's world.

## Worlds

A pack has one world: a small company that its scenarios are incidents in, one at a time.

- Standalone worlds give the answer away by their shape (a world built around one service says the problem is that service). In a shared world, every scenario sees the same hosts and services.
- The chat describes symptoms only. Every host carries normal background noise, so the faulty part doesn't stand out.
- The world resets to its base snapshot between incidents.
- **Tiers**: *small* (Incus hosts) and *standard* (plus the hosts marked `tier=standard`: Kubernetes nodes). Each scenario declares the smallest tier that still hides its shape.
- Later: campaign mode, several incidents at once.

Pack layout:

```
<pack>/
  world/
    hosts              # one host per line, boot order: name, vm|container, options
    image/image.sh     # optional: extra image setup (packages, units); runs from image/
    files/             # optional: pushed to /tmp/world on every host
    provision.sh       # optional: first boot of each host, `provision.sh <name>`
    wiki/              # optional: the in-world wiki, on the bastion in /srv/wiki and on any wiki host's web site
    agents.md          # optional: replaces the learner's AI agent instructions (default: components/bastion/AGENTS.md)
    agents.append.md   # optional: or added to the end of the default
    k8s/up.sh          # optional (standard tier): sets the cluster up (add-ons, apps), with KUBECONFIG set
  components/          # optional: the pack's own components
  welcome.md           # the new starter's welcome: the company, the job, who's who (an email)
  site/                # optional: the pack's "internet": vendor sites, forum posts, status pages (markdown)
  <challenge>/...
```

`hosts` options: `cpu`, `memory`, `disk.<name>=<size>` (extra block disk on a VM), `network=<net>` (eth0 on a private network) and `nic.<dev>=<net>` (an extra NIC on one), `config.<key>=<value>` (any Incus instance setting), `component=<name>` (from the pack's `components/`, the framework's or the library's, first match), `ssh=no`, `expose=<port>:<title>` (see Inside the world), `tier=standard` (only in standard worlds), `boot=with-previous` (starts together with the host above it; otherwise each host is fully booted before the next starts); anything else is passed to the component's `install.sh` as an environment variable. A component is a directory with `install.sh`, an optional `packages` list, an optional `image.sh` (run once when building the base image for instance types that use the component, e.g. `k8s` pre-installing Kubernetes packages into the VM image), an optional `manual.md` (the vendor's manual, on the world's internet at `vendor/<name>.md`; a component sold under several names puts one per name in `vendor/<name>.md`, and the world gets the one its `<COMPONENT>_VENDOR` option picks, default the name in `vendor/default`) and an optional `actions` (host actions it needs, below). Images are built once per distinct set of inputs (base, component packages and `image.sh`, `image/`), named by their hash. Private networks are layer-2 bridges (`warren-<net>`) with no address on the host, so the only way across is through the world's own hosts (a router, a firewall).

`warren up` builds the images, creates every host, runs each host's component and `provision.sh`, pins each host's IPv4 address, gives the bastion's learner key to every host, and snapshots the lot (VM data disks too). `warren reset` restores the snapshot and boots in `hosts` order, except the bastion: that's the learner's own machine, so their tools, dotfiles and sessions survive (it's only started, if something turned it off). Each host gets its own SSH host key at `up`, and the bastion's `known_hosts` has them all. `warren up`'s details go to `up.log` in the state directory.

## Runtimes

Pick the cheapest runtime in which the failure is still real. Only fake what the challenge isn't teaching.

| Runtime | Use for | Notes |
|---|---|---|
| `incus` | Hosts | VMs where the kernel, disks or console must be real, containers for the rest, in one Incus project (`warren`). Container disk quotas are not faithful, so use VMs when a disk's size matters. Native Linux: one package. WSL: `nestedVirtualization=true`, systemd, Zabbly packages. Size the storage pool for your worlds: a full pool pauses VMs (QEMU stops on write errors) and Incus shows them as ERROR. Mount VM data disks with `discard` so deleted files give space back. |
| `incus` + kubeadm | Kubernetes | Real k8s on world VMs (below), locally, free. Replaces kind. |
| `compose` | Not yet | For a zero-setup first example, if Incus on WSL proves too much of a barrier. Second class for real scenarios. |
| `aws` | Things only AWS does for real: IAM, SGs/VPC, IMDS, EBS, EC2 serial console | Learner's own account. Ephemeral per session. Self-managed k8s (k3s on EC2), **not EKS**. Not built. |

### Kubernetes nodes as world hosts (replaces kind)

kind nodes are privileged Docker containers on the learner's machine: outside the world (the bastion can't reach the API), a way out to the host, no PDU outlet or real console, and a reset recreates the cluster (~4 min). Instead, each node is a world host (an Incus VM), with Kubernetes installed by kubeadm (what kind runs inside its nodes anyway): the framework's `k8s` component.

```
kube1    vm   tier=standard cpu=2 memory=1536MiB component=k8s K8S_ROLE=control-plane
node1    vm   tier=standard cpu=2 memory=1GiB component=k8s K8S_ROLE=worker K8S_CONTROL_PLANE=kube1
```

Options: `K8S_CNI` (`flannel`, the default; `calico`; `cilium`, without L7; `cilium-l7`; `none`, for the pack's `k8s/up.sh` to install its own), `K8S_KUBE_PROXY=off` (for a pack's own CNI that replaces it; Cilium's is off already), `K8S_VERSION` (`1.36`), `K8S_MANAGED=yes` (below). Control plane first in `hosts`: workers join it as they're provisioned. Then `warren up` waits for the API, runs the pack's `world/k8s/up.sh` with `KUBECONFIG` set, waits for every node and pod to be Ready, gives the bastion `kubectl` and the admin kubeconfig, and snapshots. Every world script (break, check, solve) gets `KUBECONFIG` too. After a reset or snapshot, start waits until every node and running pod is Ready.

- PDU, cloud console, serial console and ssh from the bastion work on nodes as on any host. The bastion gets a kubeconfig; the API is on the world's network.
- The cluster is in the `base` snapshot. Spike (Debian trixie VMs, containerd 1.7 from Debian, Kubernetes 1.36 via kubeadm, Cilium 1.20): restore and boot, API up in ~22 s, every kube-system pod Ready and a new pod resolving a Service in 48 s. First build ~3 min.
- Sizes: control plane 1.5 GiB (uses ~1 GiB), workers 1 GiB (use ~620 MiB with Cilium and Envoy). 768 MiB workers ran out with Cilium. kubeadm's control plane memory check is skipped.
- Debian's containerd looks for CNI plugins in `/usr/lib/cni`; CNIs install into `/opt/cni/bin`. Set `bin_dir`.
- CNI is the pack's choice: a simple default; Calico for network policies only; Cilium without L7 (no Envoy, like GKE); Cilium with Envoy. Cilium only where the pack needs it.
- Managed Kubernetes: `K8S_MANAGED=yes` on the control plane makes it not a node (its kubelet runs the static pods standalone, on localhost only; the node is deleted), and `ssh=no` keeps the learner out. The library's cloud console (`CLOUD_K8S=<host>`) shows the cluster as the provider's: version, endpoint, each component's flags read-only (host action `control-plane/<host>`, from the static pod manifests), and logs once enabled in Settings. A pack sets control plane flags by editing the manifests in `provision.sh`; the learner can only read them in the console, as on a real managed service. Not yet: provider-managed add-ons on the page. The control plane has no pod network, so admission webhooks and aggregated APIs served from pods don't work (real providers tunnel for this).
- Memory: Incus's default guest RAM is shared memfd, all resident from boot, which KSM can't merge and free page reporting can't free. `warren up` gives every VM private RAM and free page reporting (`raw.qemu.conf`); the agent (`exec`, file push) still works. With five VMs (three of them Kubernetes nodes), KSM then merges ~480 MiB (was 28), and lightly used VMs give back what they free (1 GiB ones sit at ~500 MiB). Kubernetes nodes really use most of theirs (Cilium with Envoy), so size them tightly. WSL's `autoMemoryReclaim` passes the savings on to Windows.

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
<pack>/<id>/             # the id is the author's (warren test <id>); learners see a number and the title, never the id
  challenge.toml       # title, level (junior|mid|senior), tier (small|standard), optional order (a number:
                       # the list's order, for a pack whose incidents tell a story; the rest follow by name)
  chat                 # what colleagues say when the incident shows: symptoms only
  break                # starts the incident
  trigger              # optional: blocks until the incident shows; then the chat starts
  recovered            # optional: blocks until users would see it working again; the chat's `back` lines
  check                # grades the live world from the host; exit 0 = pass, text report
  hints/1.md 2.md…     # static, in order
  solution/solve.sh    # reference fix
  solution/wrong/*.sh  # optional: known wrong fixes (symptom patches); the check must fail after each
  postmortem.md        # root cause and contributing factors
```

- Scripts run from the challenge directory with `WARREN_WORLD` (the pack's world), `WARREN_TOOLS` (`tools/`, e.g. `console-probe.py`) and `INCUS_PROJECT` set.
- The id is the directory's name, and it's the author's: it may name the cause. Learners know an incident by its number in the pack's order and its `title` (`warren list`, `warren start <n>`, the page), and never see the id. `warren list --ids` shows them for authors, and every command takes either.
- `warren start <n>` resets the world, runs `break`, and watches `trigger` in the background: the learner explores until the chat says something is wrong. Once it shows, the watcher runs `recovered`, so colleagues notice when it works again, fix or no fix. `warren check`, `hint`, `solve`. A passing check resolves the incident: no more checks or hints, the chat stays, and it's recorded as solved (with its number of checks) in `solved/<pack>` in the state directory, kept across incidents, resets and `down`. A solved incident's `postmortem.md` is readable from then on (`warren postmortem [<n>]`, or the page's Incidents list). `warren reset` ends any incident. `warren test <id>` resets, breaks, asserts the incident shows and `check` fails, solves, asserts it passes (and that `recovered` notices): every scenario gets CI for free. `--wrong` also applies each known wrong fix to a freshly broken world and asserts the check rejects it, so the grading provably resists the cheap fixes. `warren check` (unless `--full`) and the test where it expects failure set `WARREN_FAIL_FAST=1`, and a long check may stop at its first failed probe. A pass always runs the whole check. Every check is counted, so passing on the fourteenth try shows. This is the main extensibility feature.
- A good `break` doesn't plant the fault; it changes something outside the world's own mess that wakes a latent one (a vendor update, growth, a new automation). Then the base world never contains the fix, and the visible mess doesn't say which incident is running.
- Checks don't wait for the fault: they bring forward the events that wake it (a cron job's next run, a burst of customers, a certificate's expiry date), so a check takes minutes, not a day. Only events outside the learner's control: never one the world's own config owns, which the learner may rightly have changed or removed.
- Checks enforce the business constraints the chat states (if the boss says the service must stay up, restarting it every few minutes isn't a fix). They run on the host for now (a grader container later) and print text; JSON when a CLI needs it.
- Later, with the first scenario that needs each: two kinds (`fix`, and `diagnose` for faults whose real fix is too big for a session: the learner submits a reproduction and structured answers), hint triggers, per-run randomisation.
- Packs are git repos for their authors. For learners, `warren pack build <pack>` writes one `.warren` file (a gzipped tar; `--include` and `--exclude` pick incidents by id or glob, for releasing a pack in stages): the world, the welcome, the site, the library components the world names (as the pack's own `components/`, so a learner needs only the framework) and each challenge's `challenge.toml` in the clear, in a directory with an opaque name in place of its id (derived from the id, so it's the same in every build and what's solved carries over; a challenge without an `order` gets one that keeps its place in the list); the rest of each challenge, minus `solution/`, in one `secret` file, scrambled with a keystream whose key is in `lib/pack.py`. `warren pack add <file|url>` installs it in the data directory (`~/.local/share/elahrairah/packs`), which is always searched. `warren` unpacks a challenge into a private temporary directory only for as long as it runs its scripts, and `warren serve` reads its chat and postmortem straight from the secret. It's obfuscation, not secrecy: it keeps answers away from a glance, a grep or a careless agent, never from a determined learner, who can read whatever runs on their machine. Results that must be trusted need the secret parts on a server. `solve` and `test` refuse a built pack: test the source. No registry. Format maps closely onto Killercoda / iximiuz layouts, so exporting stays cheap. TOML, not YAML (`serde_yaml` is archived).

## Access and realism

- Learners enter via the **bastion** (`warren shell`), with ssh keys to every host. They never use the host.
- Out-of-band console via a simulated **BMC** on a separate management network, to be discovered from the wiki. Real `login:` prompt, no autologin, no open root shells. Not built: on Incus the console exists (`incus console`), but giving the learner it without full Incus control is open.
- Can't prevent `incus exec` on the learner's own machine; detect and report it later.
- Bastion records shell history (feeds hints, postmortem timeline). Not built.

## Playing

### Outside the world: `warren serve`

The learner's front door: a small web server on the host (Python standard library). `up` starts it in the background (logging to `serve.log` in the state directory), `start`, `reset` and `test` start it again if it has stopped, and `down` stops it; `warren serve` runs it in a terminal instead. It holds what would come from outside the company in real life: the training itself, and (on its world's side) the internet.

1. **Intro**: `docs/playing.md`, the same for every pack: how to play, the rules (fair play, using AI), and setup (`warren doctor` checks the host's tools). No role play: who the learner is and where they work is the pack's, in its welcome.
2. **Welcome**: the pack's `welcome.md`, the new starter's first email: the company, the job, who's who. Also in the learner's mailbox on the bastion.
3. **Explore**: `warren shell`, the wiki, the hosts. Nothing is broken yet.
4. **Incidents**: the scenario list. Start one when ready; the chat says when something breaks. Check and hints are here too.
5. **The internet**, `http://internet/` in the world: the pack's `site/`, and each component's manuals as its vendor's documentation. No tab of its own: the learner finds it the way staff would, from the wiki's links or by knowing the address. Markdown for `curl` and MCP; rendered for a browser.

It listens three times. The learner's side (localhost:7000) has everything. A third is for host actions (below). The world's side (localhost:7001) has only the chat and the internet, read-only: no hints, checks or controls. The bastion reaches it as `http://internet/` through an Incus proxy device (`bind=instance`), so the world can look things up online without seeing the game. On the bastion, `chat [-f]` reads the chat and `mail` the welcome email.

### Chat

Chat replaces the briefing email: it's how the learner finds out something is broken, as at work. A scenario scripts it in `chat`, so it works offline and in CI:

```
# when  who    what
0       Sam    Help, the shop is down!
40s     Alex   I'm getting errors on checkout too.
3m      Sam    Last time this happened someone restarted the web server, see /srv/wiki/web.md
fail    Sam    Still broken here, I'm afraid.
pass    Sam    It's back! Thanks.
```

- `when` is a time after the incident shows (when `trigger` returns, or straight after `break` without one). `fail` lines answer each failed `warren check` in order (the last repeats); `pass` answers a passing one; `back` is said when `recovered` returns. After `back` or `pass`, the timed lines stop.
- `who` is one word; `what` is a line of markdown: it can link to the internet, or name a wiki page.
- The world can post too: a component's alerts (host actions, `chat`), marked as such, in with the people.
- The chat is derived from the challenge's `chat`, when the incident showed, the check results and the world's posts, all files in the state directory, so the game server keeps nothing in memory.
- Read it on the web page, with `warren chat` on the host, with `chat` on the bastion, or over MCP. The learner can't post yet: with NPC colleagues (see LLMs) they will.

### MCP for agents

The world's side also serves MCP at `http://internet/mcp` (streamable HTTP, JSON responses), and `~learner/.mcp.json` on the bastion points at it. Tools: `chat`, and `internet` (list or read a page). It shows the agent what the learner sees, never hints, checks or answers.

### Inside the world

In-world web services (the wiki, a status page) are library components on the world's own hosts, so they see the world's DNS and outages. The learner's browser isn't in the world, so `warren serve` lets it in: `http://<name>.localhost:7000/` is `http://<name>/` from the bastion (`.port<n>` before `.localhost` for another port; `.https` or `.https<n>` for an `https://` site, whose certificate `serve` checks against the bastion's CA bundle, showing a browser-style warning when it fails). Browsers send `*.localhost` to the machine itself whatever their proxy settings, so this works on managed machines too. `serve` tunnels each request through a web proxy on the bastion (tinyproxy, forwarded to localhost:7099), so names, routes and outages are the bastion's, and rewrites links to absolute `http://` URLs (and `https://` ones to names that can only be the world's: one label, a reserved or private ending, a world host) in what comes back (quoted ones: attributes, `url(...)`, script strings; and redirects) to match, leaving text as the world wrote it; websockets pass through. Pages that build absolute URLs in JavaScript would miss the rewrite. Cross-site posts to world sites are refused. A host can also expose a port straight to the learner's machine, bypassing the world's network: `expose=80:PDU` (an Incus proxy from localhost:7100 and up, listed under Web; containers only, `_` for a space in the title).

### Host actions

Some components act on the world from outside it, as real hardware or a cloud provider would: a PDU's outlets cut a host's power, a cloud console stops an instance or shows its serial console. Nothing in the world can reach Incus, so a component that lists them in `actions` gets `http://host-actions:7002/` on its host, the game's third listener (localhost:7002, containers only), with a fixed list (`lib/game.py`): the world's hosts and their state, power on, off (hard), cycle and graceful shutdown, the console log, the interactive serial console as a byte stream (a real `login:` prompt, nothing more), and `POST /feeds/<host>` (body `host,host`: what this host powers). Powering a host off powers off what it feeds, down the chain (a PDU plugged into another PDU), and powering it on brings back what that turned off. Only the world's own hosts; never a general way out. The learner can't reach it directly (the bastion doesn't have it), only through the component's interfaces. Needs `warren serve` running, like the chat.

Two more act as the calling host, so they need its token (`warren up` writes one per host into `/etc/host-actions.token`, sent as `Authorization: Bearer`) and a line in its component's `actions` naming them:

- `chat`: `POST /chat` (`{"who": ..., "what": ...}`) says something in the chat, marked as an alert: the world's monitoring. One line of markdown, at most 300 characters and six a minute per host. Posts are kept in `posts` in the state directory, shown whether or not an incident is running (an alert that cries wolf is part of the world's noise), and cleared by `start`, `reset`, `up` and `down`: the reset takes back whatever posted them.
- `settings`: `GET`/`PUT /settings`, a JSON object of at most 64 KB that the framework keeps for the host across resets (`settings/<host>.json`), and `up` and `down` clear. For what the learner sets up on a vendor's box, as the vendor's cloud would keep it: a reset puts the box back to its snapshot, so anything kept on it is lost. A component reads it at boot and writes it when the learner changes something. Nothing the learner keeps here may change what `break` or `check` do.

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
- **Playing** (above), not built yet: the learner posting in chat.
- **Host actions**: hosts on two PDUs (dual power supplies: off only when both are).
- **Kubernetes**: provider-managed add-ons on the cloud console's page; webhooks from a managed control plane to pods.
- **macOS**: Incus in a Lima VM. Incus VMs need nested virtualization (Apple silicon M3 or later, macOS 15); M1/M2 get containers only. Needs arm64 images. A container fallback for `vm` hosts would run most worlds there; scenarios that need a real kernel, disks, boot or clock (or isolated Kubernetes nodes) declare it and are skipped.

## Open questions

1. Final name.
2. ~~Faster kind reset (it recreates the cluster, ~4 min).~~ Nodes as world hosts, in the snapshot.
3. ~~Bastion access to the kind cluster (today Kubernetes scenarios are worked from the host).~~ The same.
4. ~~Learner console access on Incus without full Incus control.~~ Through a component: the library's cloud console has one, over host actions.

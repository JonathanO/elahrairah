# Installing elahrairah

warren runs worlds in [Incus](https://linuxcontainers.org/incus/), which only runs on Linux. So on every platform you end up with a Linux machine running Incus, with warren run on it:

- **[Linux](linux.md)**: your own machine. Install Incus and go.
- **[Windows](windows.md)**: Linux in WSL 2, with Incus inside it. Your Windows browser plays.
- **[Mac](mac.md)**: Linux in a Colima VM, with Incus inside it. Your Mac browser plays.

Each guide takes you from nothing to a running world. When it's done, carry on below.

## What you need

| | Small worlds (containers) | Standard worlds (with Kubernetes VMs), and packs with VMs |
|---|---|---|
| Memory for Linux | 4 GB free | 8 GB free; more for big packs |
| Disk | 20 GB | 40 GB or more (60 GB is comfortable) |
| CPU | any 64-bit x86 or Arm | hardware virtualization (KVM): see each guide |
| Network | for the first `warren up`: it downloads a Debian image and packages | the same, plus Kubernetes packages and container images |

The first `warren up` builds images and takes a few minutes. Later ones reuse them. `warren up basics` on a fresh Debian 13 machine: 3 minutes, of which most is the image build.

## First run

The guides end here, in a terminal on the Linux side, in your clone of elahrairah. Then:

```
./warren doctor            # every line should say ok (kubectl is only for some packs)
./warren pack add https://github.com/JonathanO/elahrairah-examples/releases/latest/download/basics.warren
./warren up basics         # builds the basics world, and starts the game's page
```

Then open **http://localhost:7000/** in your browser, and log in to the world with `./warren shell`.

`pack add` installs the basics pack, built for players: its world, and its incidents with their answers scrambled. It carries the library components it needs, so elahrairah is the only repo you need to play.

The page is `warren serve`, which `up` starts in the background. It's also the world's way out: the chat and vendor manuals on the bastion, and power strips and cloud consoles acting on the hosts. If it ever stops, `start` and `reset` start it again. The page starts with how to play. From the terminal instead:

```
./warren list              # the incidents
./warren start 1           # start one; the chat says when something breaks
./warren shell             # your workstation in the world, the bastion
./warren check             # when you think it's fixed
```

`./warren up basics standard` adds the basics world's Kubernetes cluster (two VMs), which the last incident needs.

## Stopping, and coming back

- `./warren down` removes the world. `./warren up` builds it again (quickly, from the images it kept). What you've solved is remembered.
- `./warren reset` puts the world back to its starting state and ends any incident, but keeps your bastion.
- `./warren down` also stops `warren serve`. To run it in a terminal of your own instead: `./warren serve stop`, then `./warren serve`.

## Updating

```
git pull
./warren pack add https://github.com/JonathanO/elahrairah-examples/releases/latest/download/basics.warren   # the newest basics, replacing yours
./warren up basics
```

`up` rebuilds the world from the new files (new images only when what goes into them changed). What you've solved is kept.

## Other packs

A pack from someone else, as a `.warren` file or a link to one:

```
./warren pack add their-pack.warren      # or https://…/their-pack.warren
./warren down && ./warren up their-pack  # only one world at a time
```

A pack you have as a git checkout: `ELAHRAIRAH_PACKS=../their-packs ./warren up <pack>`.

## Writing packs

Clone the source of the examples and the library next to elahrairah:

```
cd ..
git clone https://github.com/JonathanO/elahrairah-examples.git
git clone https://github.com/JonathanO/elahrairah-library.git
cd elahrairah
./warren up basics      # now from the checkout, which is searched before added packs
```

Then [docs/authoring.md](../authoring.md). `./warren test <id>` needs the source; built packs have no solutions.

## When something's wrong

| What you see | What to do |
|---|---|
| `warren doctor`: `incus access` missing | You're not in the `incus-admin` group yet, or haven't logged in again since: see your platform's guide. |
| `warren up`: "this world has VMs, and Incus can't run VMs here" | No KVM. Containers-only worlds still run. To fix: your platform's guide, under VMs. |
| `warren up` hangs at "images", or hosts can't reach the network | Usually a firewall, or Docker installed on the same Linux: Incus's [firewall page](https://linuxcontainers.org/incus/docs/main/howto/network_bridge_firewalld/) says what to do for each. |
| `warren up` fails | It prints the end of its log; the whole log is `~/.local/state/elahrairah/up.log`. `up` again starts from scratch. |
| `http://localhost:7000/` doesn't load | Is `warren serve` running? `./warren doctor` says; `./warren reset` starts it (its log: `~/.local/state/elahrairah/serve.log`). On a Mac, see "Living with Colima" in its guide. |
| `http://localhost:7000/` loads, but `http://wiki.localhost:7000/` doesn't | Your browser doesn't send `*.localhost` to your machine. Chrome, Edge and Firefox do. |
| A host shows as ERROR in `incus list --project warren` | The storage pool is full: Incus pauses VMs that can't write. Make room (`incus storage info default`), then `warren up` again. |
| Anything else odd in the world | `./warren reset`. If that doesn't help, `./warren up`. |

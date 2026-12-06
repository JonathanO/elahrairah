# Writing a pack

How to make a scenario pack: a world, its incidents, and the tests that keep them honest. `design.md` is the reference for every file and option; this is the order to do things in, and what makes an incident worth playing.

The examples are from `basics` in elahrairah-examples. Copy from it freely (MIT-0).

## What you're making

A pack is one small company and the incidents that happen to it, one at a time. The learner joins as its new ops person, looks around a working world, starts an incident, hears about it in chat, fixes it from the bastion, and a check grades the live world.

The value is in the incidents. A good one is a real fault, found from real evidence, that a cheap fix doesn't make go away. Most of the work is making sure of that last part.

## Set up

A pack is a directory with a `world/`. Keep it in its own git repo, private if you want its answers to stay unknown (a published answer spoils the incident for everyone who reads it).

```
mypack/
  AGENTS.md            # from docs/AGENTS.template.md
  CLAUDE.md            # one line: @AGENTS.md
  welcome.md
  world/hosts
```

Point warren at it: `ELAHRAIRAH_PACKS=../my-packs ./warren up mypack` (a directory of packs or one pack; colon-separate several).

`AGENTS.md` keeps a learner's AI agent out of your answers, and gives yours free rein when it's helping you write them. Give the pack a canary GUID of its own (`uuidgen`), and put it in every file that gives anything away (`break`, `check`, `trigger`, `recovered`, hints, solutions, postmortem), as `basics` does.

## The world first

Build the company before any incident. A world built around one incident gives it away by its shape; a world that's a plausible small company, with every incident in it, doesn't.

1. **The company.** Who they are, what they sell, who works there, what they run, and how it got that way. Write it as `welcome.md`: the email a new starter gets on their first day (headers, a blank line, the body). `basics/welcome.md` is one.
2. **The hosts.** `world/hosts`, one per line in boot order: name, `vm` or `container`, options. Containers unless the incident needs a real kernel, disk, boot or console. Receivers before senders (the log box before the hosts that log to it), and `boot=with-previous` for hosts whose order doesn't matter, which makes resets faster.
3. **The software.** `world/image/image.sh` installs packages into the image every host shares (build once, cheap to change: a new image is built only when its inputs change). Disable services there that only some hosts run, and enable them per host in `provision.sh`.
4. **Each host's setup.** `world/provision.sh <name>` runs on each host's first boot. Files it needs go in `world/files/` (on every host in `/tmp/world`). Configure things the way the company would have: by hand, a bit inconsistently, with the odd leftover.
5. **The vendors' boxes.** Library components (`component=efrafa`, `component=pdu`, `component=cloud`, `component=wiki`) are appliances with their own interfaces, manuals and faults. Use them as the company would have bought them: see the library's README for their options.
6. **What staff know.** `world/wiki/` (markdown; on the bastion in `/srv/wiki`, and a web site if a host runs `component=wiki`): how things are meant to work, half up to date. `site/` is the world's internet, `http://internet/`: vendor pages, forum posts, a status page.

Then `warren up mypack` (details in `up.log` in the state directory, `~/.local/state/elahrairah`; it starts `warren serve` too), and walk round it as a learner would: read the welcome, `warren shell`, ssh everywhere, read the wiki. Every `up` rebuilds the world from nothing, so change the files, not the hosts.

**Noise.** Every host should look lived in: cron jobs, logs with harmless warnings, a service that's been failing for months and nobody cares, config written by three people. If only one host has anything interesting on it, that's where the learner looks first. The fault shouldn't be the only odd thing in the world.

**The world is in the clear.** A built pack scrambles each incident but ships `world/`, `welcome.md`, `site/`, components and each incident's `challenge.toml` as plain files. Nothing in them may point at a particular incident: no config that's only there for one, no wiki page that only matters to one, no title that names the cause.

## An incident, step by step

An incident is a directory in the pack. Its name is its id, and only you see it: name it after the cause if you like (`warren list --ids` shows them; learners see a number and the title, and a built pack replaces each id with an opaque name). Here's `basics/web-down`, in the order to write it.

### challenge.toml

```toml
title = "The website is down"
level = "junior"         # junior | mid | senior
tier = "small"           # small | standard (the world with its tier=standard hosts: Kubernetes)
order = 1                # optional: for a pack whose incidents tell a story
```

The title is what a colleague would say: a symptom, never the cause. It's in the clear in a built pack.

### postmortem.md

Write it first: root cause, contributing factors, the fix. If you can't write it, you don't have an incident yet. The learner reads it once they've solved the incident.

### break

Starts the incident, from the host, after a reset. `web-down`'s deploys marketing's new site with a typo and restarts nginx:

```bash
incus file push -r -p shop web1/var/www/ -q
incus exec web1 -- sh -c 'cat > /etc/nginx/sites-enabled/shop <<CONF ... CONF
systemctl restart nginx || true'
```

A break should look like something that happens: a deploy, a vendor update, a colleague's mistake, growth. The best ones don't plant the fault at all; they wake one that was already in the world (more under Craft). Its output goes to `break.log`, never to the learner.

### trigger (optional)

Blocks until the incident shows, then the chat starts. Without one, the chat starts straight after `break`. Use it when the fault takes time to show (a disk filling, a cron job's next run) or to know it really has. Exit non-zero if it never shows: `warren test` fails, and the learner's chat says the incident never showed.

```bash
end=$((SECONDS + 300))
while incus exec client -- curl -s -m 5 http://www.example/ | grep -q 'Welcome to Thistledown'; do
  ((SECONDS < end)) || exit 1
  sleep 2
done
```

### chat

What colleagues say, from when the incident shows:

```
# when  who   what
0       Sam   Is the website down for anyone else? Both the main site and the shop.
30s     Sam   Marketing put the new shop page live this afternoon, if that helps.
2m      Sam   Customers are ringing. Can we have it back quickly, please?
fail    Sam   Still down here, I'm afraid.
fail    Sam   Nope, still nothing.
back    Sam   Oh, both sites are back! Was that you?
pass    Sam   Thanks for sorting it. I'll ask Marketing to test things before they go live.
```

`fail` lines answer failed checks in turn (the last repeats), `back` is said when `recovered` returns, `pass` when a check passes. Symptoms only, in the voice of people who don't know the cause: what they see, what changed recently, what they need (if the shop must stay open while it's fixed, someone says so, and the check holds the learner to it). A colleague's theory can be wrong.

### check

The grade. It runs on the host, tests the live world the way its users would, and exits 0 for a pass. Its output is shown to the learner, so report what users would see (`shop: FAIL`), never why.

```bash
fail=0
sites() {
  incus exec client -- curl -s -m 5 http://www.example/ | grep -q 'Welcome to Thistledown' && echo "main site: ok" || { echo "main site: FAIL"; fail=1; }
  incus exec client -- curl -s -m 5 http://shop.example/ | grep -q 'Add to basket' && echo "shop: ok" || { echo "shop: FAIL"; fail=1; }
}
sites
echo "rebooting web1"
incus restart web1
"$WARREN_TOOLS/wait-booted" web1
sites
((fail)) && { echo FAIL; exit 1; }
echo PASS
```

Both sites, not just the one that's easy to bring back: deleting the shop's config isn't a fix. And again after a reboot: a fix that doesn't survive one isn't either. A slow check may stop at its first failure when `WARREN_FAIL_FAST` is set (`warren check` sets it; `--full` and passes run everything), as `basics/down-again` does.

### recovered (optional)

Blocks until users would see it working again; then colleagues say their `back` lines, fix or no fix. Usually the check's user-facing probes in a loop. `warren test` expects it to notice the reference fix within two minutes.

### hints

`hints/1.md`, `2.md`, … in order, asked for one at a time. Start with where to look, end one step short of the answer:

1. Is nginx running on web1? `systemctl status nginx`.
2. nginx says why it won't start: `journalctl -u nginx`, or check the config with `nginx -t`.
3. The newest file in `/etc/nginx/sites-enabled/` is the shop. Read it closely, line by line.

### solution

`solution/solve.sh`, the reference fix, from the host. `solution/wrong/*.sh`, the fixes a hurried engineer (or an agent) would try that only make the symptom go away: each one must fail the check. `web-down`'s `remove-shop.sh` deletes marketing's site, which brings the main site back.

Solutions never ship in a built pack.

### What every script gets

Scripts must be executable (`chmod +x`; git keeps the bit). Each one runs on your machine, from its incident's directory (unpacked into a private temporary directory, for a built pack), with `incus` pointed at the world (`INCUS_PROJECT`), and `WARREN_WORLD` (the pack's `world/`), `WARREN_TIER`, `WARREN_TOOLS` (`wait-booted <host>`, `console-probe.py`) and, with a Kubernetes cluster, `KUBECONFIG` set. Reach hosts with `incus exec`, `incus file push` and `incus file pull`; the world's own addresses and names are the hosts' (`incus exec client -- curl http://www.example/`), not yours.

## Test it

```
./warren test web-down --wrong
```

Resets, breaks, waits for `trigger`, asserts the check fails, applies `solve.sh`, asserts it passes and `recovered` notices, then applies each wrong fix to a freshly broken world and asserts the check fails every time. Run it after every change, to the incident or the world: a change to `provision.sh` can quietly fix (or break) an incident that lives somewhere else.

Then play it yourself, from a fresh `warren up` and the web page, without reading your own files. Then give it to an AI agent on the bastion (`warren shell`, start it there) and watch what it tries: every plausible wrong fix it lands on is a candidate for `solution/wrong/`, and if it solves the incident in two minutes, the incident is a junior one at most.

## Craft

**Start from something that happened.** Your own incidents are the best material: the one that took a day because the obvious cause was wrong. Change the company, names and details enough that it's yours to use.

**Wake a fault, don't plant one.** A break that edits a config file leaves a fresh mtime and a diff from the base world. Better: put the latent fault in the world for every incident (a setting that's fine at today's load, a script that can't handle a full disk), and have `break` change something outside the world's own mess that wakes it: a vendor's update, more customers, a date passing, a new automation. Then the base world never contains the fix, and its mess doesn't say which incident is running.

**Checks bring the future forward.** A fault that would recur tomorrow must recur during the check: run the cron job now, send the burst of customers, push the clock past the certificate's expiry. Only events outside the learner's control: never one the world's own config owns (a cron job in the world's crontab), which the learner may rightly have changed or removed.

**Checks enforce what the chat says.** If the boss said the service must stay up, restarting it every five minutes fails; if the shop must stay open, taking it down to fix it fails. Write down every cheap fix you can think of, make each a `solution/wrong/` script, and make the check reject it, from evidence a user would see, not by testing for your fix. Any real fix should pass, not just yours.

**Evidence, not guesswork.** The learner should be able to find the cause from inside the world: logs, a vendor's event log, a manual on the internet, a wiki page, `git log` on the host. If the only way to the cause is to guess, it's a puzzle, not an incident.

**Mislead honestly.** The wiki is out of date, a colleague's theory is wrong, a red herring sits where an AI's first guess would go. But nothing lies outright about the thing that matters: a log that says one thing while the system does another is a bug in your world, not a lesson.

**Level is the hunt, not the fix.** Junior: the cause is where the symptom points. Mid: one step removed, or behind a plausible wrong turn. Senior: several steps, an intermittent fault, misleading evidence, or a fix with a business constraint attached.

**Tier.** The smallest world that still hides the incident's shape. A Kubernetes incident needs `standard`; most others don't, and `small` is quicker for everyone.

**Design for agents.** Assume the learner has one. Agents are poor at waiting for an intermittent fault, finding an access path from a wiki page, and refusing the obvious fix; incidents that need those stay hard. What an agent finds in a minute is a junior incident whatever its level says.

## Components

A component is a box the world bought: an appliance, a vendor's service, anything with its own interfaces. Write one when no library component fits.

```
components/myappliance/
  install.sh     # runs on the host at first boot: `install.sh <host>`, the host's options as environment variables
  packages       # optional: Debian 13 packages for the image, one per line
  manual.md      # optional: the vendor's manual, at http://internet/vendor/myappliance.md
  actions        # optional, one a line: `power`, for hardware or a provider that acts on hosts from outside
                 # the world (power on, off, cycle; console log; serial console); `chat`, to post alerts in the
                 # chat; `settings`, to keep what the learner sets up across resets. All at http://host-actions:7002/
```

```
box1   container   component=myappliance ssh=no APPLIANCE_MODE=strict
```

Options that aren't the framework's (`cpu`, `memory`, `ssh`, …) reach `install.sh` as environment variables: document them at its top, with defaults, as `components/pdu/install.sh` does in the library. `ssh=no` keeps the learner off a box the vendor manages.

Components come from the pack's own `components/` first, then the framework's, then the library's. A component that only makes sense for your pack, or that exists for one of its incidents, belongs in your pack. One that's generally useful can go to the library, where it's described in general terms only: what it does and how to configure it, never which incident uses it. Give a library component several faults a scenario can switch on (as efrafa has), so its options don't point at one.

## Hand it out

```
./warren pack build mypack            # mypack.warren
./warren pack add mypack.warren       # or a link to one
```

To hold some incidents back for a later release, or build only a few: `--exclude <ids>` and `--include <ids>` (ids or globs, comma-separated; `--include` defaults to every incident). The world goes in whole either way, so give incidents an `order` to keep their numbers when more arrive; a newer build replaces the old with `pack add`, and what's solved is kept.

A built pack has the world, the welcome, the site, the library components the world uses, and each incident's `challenge.toml` in the clear; the rest of each incident scrambled; no solutions. Scrambled, not encrypted: it keeps answers away from a glance, a grep or a careless agent, not a determined learner. `solve` and `test` refuse a built pack: test the source.

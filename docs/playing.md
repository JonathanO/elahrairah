# How to play

This is break-fix training. The world is real: virtual machines and containers on your own computer, with a real network, real DNS, real logs and real faults. The scenario pack decides who you are and where you work; its welcome tells you.

## How it goes

1. **Read the welcome** (Welcome, above, or `mail` on the bastion), if the pack has one.
2. **Look around.** `warren shell` puts you on the bastion, the host you work from. From there you can `ssh` to every host. If the pack has a wiki, it's in `/srv/wiki`, and some worlds also run it as a web site. Nothing is broken yet.
3. **Start an incident** when you're ready (Incidents, above, or `warren start <n>`, its number in `warren list`). The world is reset, apart from your bastion, and at some point the chat lights up with what people are seeing.
4. **Fix it.** Work from the bastion. The chat reports symptoms, not causes.
5. **Check your fix** (Check my fix, or `warren check`). The check tests the live system, the way its users do, for long enough to know. Hints are there if you're stuck, one at a time. People may notice it's working again before you check, but only a passing check resolves the incident. Then it's ticked off on the Incidents list, and you can read what happened.

**Your browser in the world:** add `.localhost:7000` to a world address's name. `http://wiki/` is `http://wiki.localhost:7000/`, `http://db1:8080/` is `http://db1.port8080.localhost:7000/`, and an `https://` site gets `.https` too: `https://shop.example/` is `http://shop.example.https.localhost:7000/` (your browser shows no padlock; if the bastion wouldn't trust the site's certificate, you get a warning page instead of the site). You see what the bastion sees, outages included, and links in the pages you visit are rewritten to match (the text isn't). So are the links on this page. It needs no browser settings, only `warren serve` running (`warren up` starts it).

The world has its own internet, `http://internet/`: vendor manuals and the like. Web, above, if the pack has any, lists web interfaces exposed straight to your machine.

## The rules

- **Fix the cause, not the symptom.** A workaround that makes the complaints stop won't pass the check. Neither will breaking things you were told must keep working.
- **Stay inside the world.** Don't use `incus`, `docker` or `kubectl` on your own machine to look at or change the hosts, and don't read the scenario pack's files: they hold the answers. Everything you need is reachable from the bastion.
- **Trust nothing blindly.** The wiki, the chat and the docs are written by people, and people are wrong sometimes.

## Using AI

Use whatever help you'd use at work, including an AI agent. Run it on the bastion, not on your own machine, so it plays by the same rules. `~/AGENTS.md` there tells it how; the motd reminds you. It knows what you know, nothing more: it hasn't seen the answers either.

## If something's wrong with the setup

`warren doctor` checks what this machine needs. `warren reset` puts the world back to its base state and ends any incident; `warren down` removes it.

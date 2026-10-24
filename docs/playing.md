# Welcome to the warren

You've just joined a small company as its platform engineer. Its systems are real: virtual machines and containers on your own computer, with a real network, real DNS, real logs and real faults. Things will break, and fixing them is your job.

## How it goes

1. **Read your welcome email** (Welcome, above, or `mail` on the bastion). It tells you about the company, the job and who's who.
2. **Look around.** `warren shell` puts you on the bastion, the jump host everyone uses. From there you can `ssh` to every host. The company wiki is in `/srv/wiki`. Nothing is broken yet.
3. **Start an incident** when you're ready (Incidents, above, or `warren start <incident>`). The world is reset, and at some point the chat lights up: colleagues tell you what they're seeing.
4. **Fix it.** Work from the bastion, as you would at work. Your colleagues only know the symptoms.
5. **Check your fix** (Check my fix, or `warren check`). The check tests the live system, the way users do, for long enough to know. Hints are there if you're stuck, one at a time.

## The rules

- **Fix the cause, not the symptom.** A workaround that makes the complaints stop won't pass the check. Neither will breaking the things your colleagues told you must keep working.
- **Stay inside the world.** Don't use `incus`, `docker` or `kubectl` on your own machine to look at or change the hosts, and don't read the scenario pack's files: they hold the answers. Everything you need is reachable from the bastion.
- **The wiki is your colleagues' notes**, written over the years, in a hurry.

## Using AI

Use whatever help you'd use at work, including an AI agent. Run it on the bastion, not on your own machine, so it plays by the same rules. `~/AGENTS.md` there tells it how; the motd reminds you. It knows what you know, nothing more: it hasn't seen the answers either.

## If something's wrong with the setup

`warren doctor` checks what this machine needs. `warren reset` puts the world back to its base state; `warren down` removes it.

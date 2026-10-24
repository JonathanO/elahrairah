#!/bin/sh
# The learner's way in. up.sh gives its learner key to every host, puts the world's wiki in /srv/wiki
# (vendor manuals in /srv/wiki/vendor), the welcome email in the learner's mailbox and the agent
# instructions in ~learner/AGENTS.md.
set -eu
printf 'Welcome. Read your mail with: mail. Runbooks and notes: /srv/wiki\nUsing an AI agent? It should read ~/AGENTS.md.\n' > /etc/motd
ln -sf s-nail /usr/bin/mail  # Debian 13's s-nail has no `mail`

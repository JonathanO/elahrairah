#!/bin/sh
# The learner's way in. up.sh gives its learner key to every host, puts the world's wiki in /srv/wiki,
# the welcome email in the learner's mailbox, the agent instructions in ~learner/AGENTS.md, and
# http://internet/ (the game's side of the world: chat, vendor docs, MCP) on the bastion.
set -eu
printf 'Welcome. Read your mail with: mail. Runbooks and notes: /srv/wiki\nThe company chat: chat. Docs from the internet: http://internet/\nUsing an AI agent? It should read ~/AGENTS.md.\n' > /etc/motd
install -m 755 "$(dirname "$0")/chat" /usr/local/bin/chat
ln -sf s-nail /usr/bin/mail  # Debian 13's s-nail has no `mail`

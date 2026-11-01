#!/bin/sh
# The learner's way in. up.sh gives its learner key to every host, puts the world's wiki in /srv/wiki,
# the welcome email in the learner's mailbox, the agent instructions in ~learner/AGENTS.md, and
# http://internet/ (the game's side of the world: chat, vendor docs, MCP) on the bastion, and forwards
# localhost:7099 on the learner's machine to its web proxy.
set -eu
printf 'Welcome. Read your mail with: mail. Runbooks and notes: /srv/wiki\nThe company chat: chat. Docs from the internet: http://internet/\nUsing an AI agent? It should read ~/AGENTS.md.\n' > /etc/motd
install -m 755 "$(dirname "$0")/chat" /usr/local/bin/chat
ln -sf s-nail /usr/bin/mail  # Debian 13's s-nail has no `mail`
# The way in for the learner's browser: warren serve tunnels http://<name>.localhost:7000/ through this,
# so it sees what the bastion sees (up.sh forwards 127.0.0.1:7099 on the learner's machine to it).
cat > /etc/tinyproxy/tinyproxy.conf <<'CONF'
User tinyproxy
Group tinyproxy
Port 8888
Listen 127.0.0.1
Timeout 600
Allow 127.0.0.1
DisableViaHeader Yes
LogLevel Error
MaxClients 100
CONF
systemctl enable -q tinyproxy

#!/bin/sh
# The learner's way in. up.sh gives its learner key to every host, puts the world's wiki in /srv/wiki,
# the welcome email in the learner's mailbox, the agent instructions in ~learner/AGENTS.md, and
# http://internet/ (the game's side of the world: chat, vendor docs, MCP) on the bastion, and forwards
# localhost:7099 on the learner's machine to its web proxy.
set -eu
cat > /etc/motd <<'MOTD'
Welcome. Start at http://localhost:7080/ in your browser (how to play, incidents, clickable links).
On this host: mail, chat, /srv/wiki, and http://internet/ (for curl / w3m).
To open an in-world URL in your own browser, add .localhost:7080 (e.g. http://wiki.localhost:7080/).
Using an AI agent? It should read ~/AGENTS.md.
MOTD
install -m 755 "$(dirname "$0")/chat" /usr/local/bin/chat
ln -sf s-nail /usr/bin/mail  # Debian 13's s-nail has no `mail`
# The way in for the learner's browser: warren serve tunnels http://<name>.localhost:7080/ through this,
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

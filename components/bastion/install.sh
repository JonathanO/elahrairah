#!/bin/sh
# The learner's way in. up.sh gives its learner key to every host, puts the world's wiki in /srv/wiki
# (vendor manuals in /srv/wiki/vendor) and the agent instructions in ~learner/AGENTS.md.
set -eu
printf 'Welcome. Runbooks and notes: /srv/wiki\nUsing an AI agent? It should read ~/AGENTS.md.\n' > /etc/motd

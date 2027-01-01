#!/bin/sh
# Base image for every host: Debian 13, common tools, the learner's account, plus $PACKAGES
# (what the world's components need) and the world's image/image.sh.
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
  procps iproute2 cron openssh-server openssh-client sudo curl ca-certificates git less python3 tcpdump \
  $PACKAGES >/dev/null
useradd -m -s /bin/bash learner && echo 'learner ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/learner
# Fall back to xterm-256color when this host lacks terminfo for the caller's TERM (e.g. xterm-ghostty).
cat > /etc/profile.d/term.sh <<'EOF'
if [ -n "${TERM:-}" ] && command -v infocmp >/dev/null 2>&1 && ! infocmp "$TERM" >/dev/null 2>&1; then
  export TERM=xterm-256color
fi
EOF
# ssh is enabled per host at first boot.
systemctl disable ssh >/dev/null 2>&1 || true
[ -f /tmp/image/image.sh ] && (cd /tmp/image && sh ./image.sh)
apt-get clean
rm -rf /var/lib/apt/lists/*

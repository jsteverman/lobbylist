#!/usr/bin/env bash
# One-time server bootstrap for Ubuntu 24.04 on Lightsail.
# Run as a sudoer: bash setup.sh <git-repo-url>
set -euo pipefail

REPO_URL="${1:?usage: setup.sh <git-repo-url>}"

# system user + directories
sudo useradd --system --home /opt/lobbylist --shell /usr/sbin/nologin lobbylist || true
sudo mkdir -p /opt/lobbylist /var/lib/lobbylist

# app: clone + lean install (no ML deps — the server only serves)
sudo git clone "$REPO_URL" /opt/lobbylist || sudo git -C /opt/lobbylist pull
curl -LsSf https://astral.sh/uv/install.sh | sudo env UV_INSTALL_DIR=/usr/local/bin sh
cd /opt/lobbylist && sudo uv sync --no-dev
sudo chown -R lobbylist:lobbylist /opt/lobbylist /var/lib/lobbylist

# caddy (official repo)
sudo apt-get update -q
sudo apt-get install -y -q debian-keyring debian-archive-keyring apt-transport-https curl
curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key \
  | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt \
  | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo apt-get update -q && sudo apt-get install -y -q caddy

# wire up services (edit the Caddyfile domain first)
sudo cp /opt/lobbylist/deploy/Caddyfile /etc/caddy/Caddyfile
sudo cp /opt/lobbylist/deploy/lobbylist.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable lobbylist caddy

echo "Next: push the database (deploy/push_db.sh from your build machine),"
echo "set your domain in /etc/caddy/Caddyfile, open ports 80/443 in the"
echo "Lightsail firewall, then: sudo systemctl start lobbylist caddy"

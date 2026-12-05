#!/usr/bin/env bash
# Push a freshly built database to the server with an atomic swap.
# Run from the build machine: bash deploy/push_db.sh <host> [db-file]
# <host> is an ssh target (e.g. ubuntu@lobbylist.example.com).
set -euo pipefail

HOST="${1:?usage: push_db.sh <ssh-host> [db-file]}"
DB="${2:-data/db/2021-2024.sqlite}"

rsync --progress --partial "$DB" "$HOST":/tmp/lobbylist-db.new
ssh "$HOST" "sudo install -o lobbylist -g lobbylist -m 0644 /tmp/lobbylist-db.new /var/lib/lobbylist/db.sqlite.new \
  && sudo mv /var/lib/lobbylist/db.sqlite.new /var/lib/lobbylist/db.sqlite \
  && rm /tmp/lobbylist-db.new \
  && sudo systemctl restart lobbylist"
echo "deployed $(du -h "$DB" | cut -f1) and restarted"

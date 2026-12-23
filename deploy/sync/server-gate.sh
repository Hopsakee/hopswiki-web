#!/usr/bin/env bash
# Runs on the server as the forced command for the hopswiki-sync key.
# Whatever the client asks for, only two things are possible:
#   push into the wiki folder with rsync, and hopswiki-reload.
# Nothing the client sends is ever executed: it must match one of these strings
# exactly, and then a fixed command runs. rrsync is no option here, it rejects
# the --dirs that macOS rsync (openrsync) sends. Changing the rsync flags in
# sync-wiki.sh therefore means changing the string below too.
#
# authorized_keys line (one line):
#   restrict,command="/home/ubuntu/bin/hopswiki-sync-gate" ssh-ed25519 AAAA... hopswiki-sync
set -euo pipefail

WIKI_DIR="${1:-/mnt/HC_Volume_105122334/hopswiki/wiki}"

case "${SSH_ORIGINAL_COMMAND:-}" in
  "rsync --server --delete-before -r -t -z --dirs . .")
    cd "$WIKI_DIR"
    exec rsync --server --delete-before -r -t -z --dirs . .
    ;;
  hopswiki-reload)
    # From inside the container: the public URL sits behind Authelia, and this
    # way the token never leaves the container.
    exec docker exec hopswiki-web uv run python3 -c '
import pathlib, sys, urllib.error, urllib.request
token = pathlib.Path("/run/secrets/reload_token").read_text().strip()
req = urllib.request.Request("http://127.0.0.1:8080/_reload", method="POST",
                             headers={"X-Reload-Token": token})
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        print(r.status, r.read().decode())
except urllib.error.HTTPError as e:
    print(e.code, e.read().decode())
    sys.exit(1)
'
    ;;
  *)
    echo "hopswiki-sync: refused" >&2
    exit 1
    ;;
esac

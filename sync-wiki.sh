#!/usr/bin/env bash
# Sync the local wiki folder to the server, then make hopswiki-web re-read it.
#
# Runs unattended from launchd (see deploy/sync/install.sh) or by hand:
#   ./sync-wiki.sh [source-dir]
#
# Uses a dedicated SSH key that can do exactly two things on the server: write
# in the wiki folder and trigger the reload (deploy/sync/server-gate.sh). The
# key is encrypted; askpass.sh reads its passphrase from the login Keychain. That
# works with a locked screen, but not with a locked Keychain, so that case gets
# its own warning.
#
# Machine-specific settings live in ~/.config/hopswiki-sync/config, not here:
#   NOTIFY_DIR=...   folder with ntfy-topic (and optional ntfy-server/ntfy-token)
#   LIBRARY_DIR=...  the Library, for the list of waiting documents and the covers
#
# Exit: 0 ok, 2 bad source, 3 no passphrase, 4 rsync failed, 5 reload failed.
set -uo pipefail

CONF_DIR="${HOPSWIKI_SYNC_DIR:-$HOME/.config/hopswiki-sync}"
NOTIFY_DIR=""
LIBRARY_DIR="${LIBRARY_DIR:-$HOME/Drive/Library}"
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=/dev/null
[ -f "$CONF_DIR/config" ] && . "$CONF_DIR/config"

WIKI_SRC="${1:-${WIKI_SRC:-$HOME/Obsidian/Hopswiki/Hopswiki}}"
WIKI_SRC="${WIKI_SRC%/}/"  # trailing slash: copy the contents, not the folder
SERVER="${SERVER:-ubuntu@hopsakee.top}"
SSH_KEY="${SSH_KEY:-$CONF_DIR/id_ed25519}"
SSH_PORT="${SSH_PORT:-22}"
export KEYCHAIN="${KEYCHAIN:-$HOME/Library/Keychains/login.keychain-db}"
export SSH_ASKPASS="$HERE/askpass.sh" SSH_ASKPASS_REQUIRE=force
COUNT_FILE="$CONF_DIR/last-count"
STAMP_FILE="$CONF_DIR/.last-sync"  # the web app shows this time
LIBRARY_FILE="$CONF_DIR/.library.json"  # and this list
COVERS_DIR="$CONF_DIR/.covers"  # and these covers

SSH_CMD="/usr/bin/ssh -p $SSH_PORT -i $SSH_KEY -o IdentitiesOnly=yes -o UseKeychain=no \
-o AddKeysToAgent=no -o IdentityAgent=none -o PreferredAuthentications=publickey -o ConnectTimeout=20 -o ServerAliveInterval=15 \
-o StrictHostKeyChecking=yes -o UserKnownHostsFile=$CONF_DIR/known_hosts"

log() { printf '%s sync-wiki: %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"; }

notify() {
  local topic server curl_config
  /usr/bin/osascript -e 'on run a' -e 'display notification (item 1 of a) with title "Hopswiki"' \
    -e 'end run' "$1" >/dev/null 2>&1
  if [ -z "$NOTIFY_DIR" ] || [ ! -s "$NOTIFY_DIR/ntfy-topic" ]; then
    log "no phone notification: ntfy is not configured"; return
  fi
  topic="$(tr -d '\n' < "$NOTIFY_DIR/ntfy-topic")"
  server="https://ntfy.sh"
  [ -s "$NOTIFY_DIR/ntfy-server" ] && server="$(tr -d '\n' < "$NOTIFY_DIR/ntfy-server")"
  # The topic is a secret: pass it on stdin so it never shows up in `ps`.
  curl_config="url = \"$server/$topic\""
  [ -s "$NOTIFY_DIR/ntfy-token" ] && curl_config="$curl_config
header = \"Authorization: Bearer $(tr -d '\n' < "$NOTIFY_DIR/ntfy-token")\""
  if printf '%s\n' "$curl_config" | /usr/bin/curl -fsS --max-time 20 -K - \
      -H 'Title: Hopswiki' --data-raw "$1" >/dev/null 2>&1; then
    log "phone notification sent"
  else
    log "phone notification FAILED"
  fi
}

fail() {  # exit code, log line, message for the user
  log "$2"
  notify "$3"
  exit "$1"
}

[ -d "$WIKI_SRC" ] || fail 2 "source $WIKI_SRC does not exist" \
  "Wiki niet bijgewerkt: de bronmap is niet gevonden."

# An unreadable folder must stop here: an empty path would turn into "/".
resolved="$(cd "$WIKI_SRC" 2>/dev/null && pwd)"
if [ -z "$resolved" ] || [ "$resolved" = / ] || [ ! -d "$resolved/sources" ]; then
  fail 2 "source $WIKI_SRC cannot be opened or is not a wiki" \
    "Wiki niet bijgewerkt: de bronmap kan niet worden geopend of is geen wiki."
fi
WIKI_SRC="$resolved/"

count="$(find "$WIKI_SRC" -type f -name '*.md' | wc -l | tr -d ' ')"
last="$(cat "$COUNT_FILE" 2>/dev/null)"
case "$last" in ''|*[!0-9]*) last=0 ;; esac
# rsync --delete mirrors losses too, so a half-empty source must not get through.
if [ "$count" -eq 0 ] || [ $((count * 10)) -lt $((last * 9)) ]; then
  fail 2 "refusing: $count pages now, $last at the last sync (delete $COUNT_FILE if this is right)" \
    "Wiki niet bijgewerkt: de vault heeft opeens veel minder pagina's ($count, was $last)."
fi

if [ -z "$("$HERE/askpass.sh" </dev/null 2>/dev/null)" ]; then
  fail 3 "no passphrase from the Keychain; run: security unlock-keychain $KEYCHAIN" \
    "Wiki niet bijgewerkt: het wachtwoord van de sleutel is niet te lezen, waarschijnlijk is de Sleutelhanger op slot. Voer op de Mac uit: security unlock-keychain ~/Library/Keychains/login.keychain-db"
fi

log "syncing $count pages from $WIKI_SRC"
date '+%Y-%m-%dT%H:%M:%S%z' > "$STAMP_FILE"

# These never block the sync: what cannot be made new goes along as it was last
# time. Both run from /, because Python must not start inside the Library:
# anything placed there could then be run as code.
from_library() {  # script, output
  (cd / && /usr/bin/perl -e 'alarm 120; exec @ARGV' /usr/bin/python3 -I \
    "$HERE/$1" "$LIBRARY_DIR" "${WIKI_SRC}sources" "$2" </dev/null)
}
missed=""
from_library library-list.py "$LIBRARY_FILE" || missed="de lijst met wachtende documenten"
from_library library-covers.py "$COVERS_DIR" || missed="${missed:+$missed en }de omslagen"
if [ -n "$missed" ]; then
  log "not updated: $missed"
  notify "De wiki wordt wel bijgewerkt, maar niet: $missed."
fi
extras=("$STAMP_FILE")
[ -s "$LIBRARY_FILE" ] && extras+=("$LIBRARY_FILE")
[ -d "$COVERS_DIR" ] && extras+=("$COVERS_DIR")

# The gate fixes the target folder and only accepts exactly these flags.
/usr/bin/rsync -rtz --delete --exclude='.obsidian/' --exclude='.DS_Store' \
  -e "$SSH_CMD" "$WIKI_SRC" "${extras[@]}" "$SERVER:." \
  || fail 4 "rsync failed, reload skipped" "Wiki niet bijgewerkt: het kopiëren naar de server is mislukt."

$SSH_CMD "$SERVER" hopswiki-reload </dev/null \
  || fail 5 "reload failed" "Wiki gekopieerd, maar de webapp heeft hem niet opnieuw ingelezen."

echo "$count" > "$COUNT_FILE"
log "done"

#!/usr/bin/env bash
# Install the daily wiki sync on a Mac. Copies the script out of this repo, so
# the job keeps working when the repo is moved or removed. Re-run to update.
#
#   deploy/sync/install.sh            install or update
#   deploy/sync/install.sh --remove   stop and remove the job (keeps the key)
set -euo pipefail

LABEL="nl.hopsakee.hopswiki-sync"
CONF_DIR="$HOME/.config/hopswiki-sync"
LOG_DIR="$HOME/Library/Logs/hopswiki-sync"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
if [ "${1:-}" = "--remove" ]; then
  rm -f "$PLIST" "$CONF_DIR/sync-wiki.sh" "$CONF_DIR/library-list.py" "$CONF_DIR/library-covers.py" "$CONF_DIR/askpass.sh"
  echo "removed"; exit 0
fi

for f in id_ed25519 known_hosts; do
  [ -s "$CONF_DIR/$f" ] || { echo "missing $CONF_DIR/$f" >&2; exit 1; }
done
mkdir -p "$LOG_DIR"
install -m 755 "$REPO/sync-wiki.sh" "$REPO/library-list.py" "$REPO/library-covers.py" \
  "$REPO/askpass.sh" "$CONF_DIR/"

# 04:30 follows the nightly wiki ingest. RunAtLoad catches up after a login,
# because launchd skips runs that were due while the Mac was off.
cat > "$PLIST" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$CONF_DIR/sync-wiki.sh</string></array>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>4</integer><key>Minute</key><integer>30</integer></dict>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$LOG_DIR/sync.log</string>
  <key>StandardErrorPath</key><string>$LOG_DIR/sync.log</string>
</dict>
</plist>
P
plutil -lint -s "$PLIST"
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "installed: daily at 04:30, log in $LOG_DIR/sync.log"

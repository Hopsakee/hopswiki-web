#!/usr/bin/env bash
# Make a new SSH key for the sync, with its passphrase only in the login Keychain.
#
#   deploy/sync/new-key.sh           make it, next to the key in use
#   deploy/sync/new-key.sh --use     start using it, once the server knows it
set -euo pipefail

CONF_DIR="${HOPSWIKI_SYNC_DIR:-$HOME/.config/hopswiki-sync}"
KEYCHAIN="${KEYCHAIN:-$HOME/Library/Keychains/login.keychain-db}"
KEY="$CONF_DIR/id_ed25519"
ASKPASS="$(cd "$(dirname "$0")/../.." && pwd)/askpass.sh"
export KEYCHAIN

if [ "${1:-}" = "--use" ]; then
  [ -s "$KEY.new" ] || { echo "no new key in $CONF_DIR" >&2; exit 1; }
  mv -f "$KEY.new" "$KEY"
  mv -f "$KEY.new.pub" "$KEY.pub"
  echo "now in use"; exit 0
fi
[ ! -e "$KEY.new" ] || { echo "$KEY.new exists already" >&2; exit 1; }

# printf and read are shell built-ins and `security -i` reads from stdin, so the
# passphrase never shows up in the list of running programs.
pass="$(openssl rand -hex 32)"
printf 'add-generic-password -U -s hopswiki-sync -a ssh-key -T /usr/bin/security -w %s "%s"\n' \
  "$pass" "$KEYCHAIN" | security -i
[ "$("$ASKPASS")" = "$pass" ] || { echo "the Keychain did not keep the passphrase" >&2; exit 1; }
unset pass

SSH_ASKPASS="$ASKPASS" SSH_ASKPASS_REQUIRE=force \
  ssh-keygen -q -t ed25519 -a 100 -C hopswiki-sync -f "$KEY.new" </dev/null
if ssh-keygen -y -P '' -f "$KEY.new" >/dev/null 2>&1; then
  rm -f "$KEY.new" "$KEY.new.pub"; echo "the key was not encrypted, removed it" >&2; exit 1
fi
cat "$KEY.new.pub"

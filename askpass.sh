#!/usr/bin/env bash
# Gives ssh the passphrase of the sync key. ssh runs this itself (SSH_ASKPASS).
#
# It comes from the login Keychain, which stays open after logging in. The place
# where ssh-add --apple-use-keychain puts passphrases is closed whenever the
# screen is locked, so a nightly job cannot use that.
#
# The only part of the sync that knows where the passphrase is kept.
# Time-limited: in a GUI session this can open a dialog and wait.
exec /usr/bin/perl -e 'alarm 15; exec @ARGV' /usr/bin/security find-generic-password \
  -s hopswiki-sync -a ssh-key -w \
  "${KEYCHAIN:-$HOME/Library/Keychains/login.keychain-db}"

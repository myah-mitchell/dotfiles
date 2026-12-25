#!/bin/sh
# Create this machine's commit-signing key and the allowed-signers file that
# machine-git/.config/git/machine.gitconfig names.
#
# Runs as a dfutil script tool in the machine-git preset. It never replaces an
# existing key: a new key would need adding to GitHub again, and commits signed
# with the old one would stop verifying locally. The key has no passphrase, so
# Claude's commits can be signed without anyone present; it only proves which
# machine made a commit, and grants no access to anything.
set -eu

key="$HOME/.ssh/id_ed25519_machine_signing"
signers="$HOME/.config/git/machine-allowed-signers"
principal="machine-signing@$(uname -n)"

mkdir -p "$HOME/.ssh" "$(dirname "$signers")"
chmod 700 "$HOME/.ssh"

if [ -f "$key" ]; then
  echo "machine-signing-key: keeping the existing $key"
else
  ssh-keygen -q -t ed25519 -N '' -C "$principal" -f "$key"
  echo "machine-signing-key: created $key"
fi

# Rewritten every run, so it always matches the key on disk.
printf '%s %s\n' "$principal" "$(cut -d' ' -f1,2 "$key.pub")" > "$signers"

cat <<MSG
machine-signing-key: add this public key to GitHub as a Signing Key
(Settings > SSH and GPG keys > New SSH key, Key type: Signing Key):

$(cat "$key.pub")

Then log in gh with this machine's fine-grained token:

GH_CONFIG_DIR=~/.config/gh-machine gh auth login --hostname github.com --git-protocol https
MSG

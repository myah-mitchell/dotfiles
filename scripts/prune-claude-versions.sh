#!/bin/sh
# Delete every Claude Code version except the one in use.
#
# Runs as the claude tool's dfutil post_apply hook, so it runs on every apply.
# Claude Code's native updater puts each version in
# ~/.local/share/claude/versions/<version> (300 to 350MB each) and repoints
# ~/.local/bin/claude at the new one, but never deletes old ones.
#
# Does nothing unless the launcher resolves to an entry in the versions
# directory, so an unexpected layout can't delete the version in use. Also
# keeps any version a running process was started from (a long-lived session
# re-executes its own binary) and anything changed in the last day, which may
# be a download the updater hasn't switched to yet.
set -eu

versions="$HOME/.local/share/claude/versions"
launcher="$HOME/.local/bin/claude"

[ -d "$versions" ] || exit 0
# Canonical, to compare with readlink -f when $HOME is reached through a link.
versions=$(cd "$versions" && pwd -P)
current=$(readlink -f "$launcher" 2>/dev/null) || exit 0
case "$current" in
  "$versions"/*) ;;
  *) exit 0 ;;
esac
# The entry under versions/ that the launcher points into.
keep="$versions/$(printf '%s\n' "${current#"$versions"/}" | cut -d/ -f1)"
[ -e "$keep" ] || exit 0

# Executables of running processes, resolved, one per line.
running=$(for exe in /proc/[0-9]*/exe; do readlink -f "$exe" 2>/dev/null; done || true)

# True when a running process was started from inside $1.
in_use() {
  printf '%s\n' "$running" | {
    while IFS= read -r path; do
      case "$path" in "$1" | "$1"/*) exit 0 ;; esac
    done
    exit 1
  }
}

for entry in "$versions"/* "$versions"/.[!.]*; do
  [ -e "$entry" ] || [ -L "$entry" ] || continue
  [ "$entry" = "$keep" ] && continue
  in_use "$entry" && continue
  [ -n "$(find "$entry" -maxdepth 0 -newermt '-1 day' 2>/dev/null)" ] && continue
  echo "removing old Claude Code version $(basename "$entry")"
  rm -rf "$entry"
done

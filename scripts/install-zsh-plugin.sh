#!/bin/sh
# Install a zsh plugin from the source tarball at a pinned git tag.
#
# Usage: install-zsh-plugin.sh <name> <owner/repo> <tag>
# Runs as a dfutil script tool with `versions = "tags"`, which resolves the
# tool's pin against the repo's git tags and passes the tag in as
# $DFUTIL_VERSION. These repos publish no GitHub Releases to download.
#
# The plugin lands in $DFUTIL_TOOL_DIR/<name> and is linked at
# <prefix>/share/zsh/plugins/<name>, which is where .zshrc sources it from.
set -eu

name=${1:?usage: install-zsh-plugin.sh <name> <owner/repo> <tag>}
repo=${2:?missing repo}
tag=${3:?missing tag}

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

curl -fsSL --connect-timeout 30 --max-time 120 --retry 2 \
  "https://github.com/${repo}/archive/refs/tags/${tag}.tar.gz" -o "$tmp/src.tar.gz"
mkdir "$tmp/src"
tar -xzf "$tmp/src.tar.gz" -C "$tmp/src" --strip-components=1

rm -rf "${DFUTIL_TOOL_DIR:?}/${name}"
mkdir -p "$DFUTIL_TOOL_DIR" "$DFUTIL_PREFIX/share/zsh/plugins"
mv "$tmp/src" "$DFUTIL_TOOL_DIR/$name"

# A real directory here is a plugin unpacked in place by hand or by another
# installer. ln -sfn would create the link inside it, so remove it first.
link="$DFUTIL_PREFIX/share/zsh/plugins/$name"
if [ -d "$link" ] && [ ! -L "$link" ]; then
  rm -rf "$link"
fi
ln -sfn "$DFUTIL_TOOL_DIR/$name" "$link"

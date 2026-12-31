#!/bin/bash
# Windows-side setup under WSL2: the Nerd Font. Runs as the install command of
# the `windows-setup` dfutil tool, from the repo root. Never fails the run:
# every problem is a warning.
#
# Needs WSL interop.
set -u

warn() { echo "warning: $*" >&2; }

interop_ok=false
if [ "$(head -1 /proc/sys/fs/binfmt_misc/WSLInterop 2>/dev/null)" = enabled ]; then
  interop_ok=true
elif command -v powershell.exe >/dev/null 2>&1 &&
  powershell.exe -NonInteractive -c "exit 0" >/dev/null 2>&1; then
  interop_ok=true
fi
if [ "$interop_ok" = false ]; then
  warn "WSL interop is disabled, skipping Windows setup."
  warn "Add 'enabled=true' under [interop] in /etc/wsl.conf, run 'wsl --shutdown', and reopen."
  exit 0
fi

script=$(wslpath -w "$PWD/windows-setup.ps1")
echo "Running Windows setup (font)"
powershell.exe -NonInteractive -ExecutionPolicy Bypass -File "$script" 2>&1 |
  tr -d '\r\0' | grep -v '^$' ||
  warn "PowerShell step had warnings (non-fatal)"
exit 0

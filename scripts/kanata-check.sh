#!/bin/sh
# Checks the system setup kanata needs and dfutil can't do, since it installs
# nothing system-wide. Run it by hand after the setup steps in the README:
# dfutil doesn't print a hook's output, so this isn't wired to one.
# Exits 1 when something is missing.
#
# Usage: sh scripts/kanata-check.sh
set -u

missing=0
note() {
    [ "$missing" -eq 0 ] && echo "kanata: system setup is incomplete, so the keymap won't load yet:"
    missing=1
    echo "  - $1"
}

groups=" $(id -nG) "
for group in input uinput; do
    case "$groups" in
        *" $group "*) ;;
        *) note "this session isn't in the '$group' group (add the user, then log out and back in)" ;;
    esac
done

if [ ! -e /dev/uinput ]; then
    note "/dev/uinput doesn't exist (load the uinput module)"
elif [ ! -w /dev/uinput ]; then
    note "/dev/uinput isn't writable (add the udev rule that gives it to the uinput group)"
fi

if command -v ldconfig >/dev/null 2>&1 &&
    ! ldconfig -p 2>/dev/null | grep -q 'libayatana-appindicator3\.so'; then
    note "libayatana-appindicator isn't installed, which kanata-tray needs for its tray icon"
fi

if [ "$missing" -eq 0 ]; then
    echo "kanata: system setup is complete"
    exit 0
fi
echo "  See \"Remapping a laptop keyboard\" in the README for the commands."
exit 1

#!/bin/bash
# Turns a Raspberry Pi (Raspberry Pi OS Lite, no desktop) into a display of your Leinwand: boots straight into a
# full-screen browser that shows it.
#
#   sudo pi/install.sh http://SERVER:8765/     install, or change the address
#   sudo pi/install.sh --uninstall
#
# Installs the packages cage and cog, /usr/local/share/leinwand/boot.html and leinwand-display.service, which takes
# over the console on tty1. The browser runs as the user who called sudo (LEINWAND_USER=name for another one).
set -euo pipefail

usage() { sed -n '2,10s/^# \{0,1\}//p' "$0"; }
unit=/etc/systemd/system/leinwand-display.service
share=/usr/local/share/leinwand
here=$(cd "$(dirname "$0")" && pwd)

case ${1:-} in
  "" ) usage >&2; exit 2 ;;
  -h|--help) usage; exit 0 ;;
esac
[ "$(id -u)" = 0 ] || { echo "run this with sudo" >&2; exit 1; }

if [ "$1" = --uninstall ]; then
  systemctl disable --now leinwand-display.service 2>/dev/null || true
  rm -f "$unit" "$share/boot.html"
  rmdir "$share" 2>/dev/null || true
  systemctl daemon-reload
  systemctl start getty@tty1.service
  echo "removed (the packages cage and cog are still there)"
  exit 0
fi

url=${1%/}/
pattern='^https?://[][A-Za-z0-9._:/-]+$'
[[ $url =~ $pattern ]] || { echo "not an address like http://192.168.1.10:8765/: $1" >&2; exit 2; }
user=${LEINWAND_USER:-${SUDO_USER:-}}
if [ -z "$user" ] || [ "$user" = root ] || ! id "$user" >/dev/null 2>&1; then
  echo "which user should the browser run as? LEINWAND_USER=name" >&2; exit 2
fi
if systemctl is-active --quiet display-manager.service; then
  echo "A desktop is running and would fight over the screen. Switch to the console first: sudo raspi-config," >&2
  echo "System Options, Boot, Console. Or stay on the desktop and open $url in a full-screen browser." >&2
  exit 1
fi

apt-get update
apt-get install -y cage cog
install -d "$share"
sed "s|@URL@|$url|g" "$here/boot.html" >"$share/boot.html"
sed "s|@USER@|$user|g" "$here/leinwand-display.service" >"$unit"
chmod 644 "$share/boot.html" "$unit"
systemctl daemon-reload
systemctl enable leinwand-display.service
systemctl restart leinwand-display.service
sleep 3
systemctl is-active --quiet leinwand-display.service || { journalctl -u leinwand-display.service -n 20 --no-pager >&2; exit 1; }
echo "The screen shows $url, also after a restart. Log: journalctl -u leinwand-display"

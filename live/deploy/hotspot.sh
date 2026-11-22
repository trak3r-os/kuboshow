#!/usr/bin/env bash
# Wi-Fi access point for the desk, for venues without a network.
#
#   sudo ./hotspot.sh [--ssid NAME] [--password PASS]   create it (or update it)
#   sudo ./hotspot.sh --remove                          delete it
#
# The Pi answers on 10.42.0.1 while the hotspot is up, so the desk is http://10.42.0.1:8090 and the
# on-screen banner shows that address. The connection starts at a low priority: if a known Wi-Fi is
# in range the Pi joins it, and it falls back to the hotspot only when none is. One radio cannot be
# a client and an access point at the same time, so while the hotspot is up the Pi has no Wi-Fi
# internet (a cable still works). The passphrase is read from --password or KUBOSHOW_HOTSPOT_PASSWORD,
# or asked for; it is stored by NetworkManager, never in this repository.
set -euo pipefail

NAME="kuboshow-hotspot"
SSID="KuboShow"
IFACE="${KUBOSHOW_HOTSPOT_IFACE:-wlan0}"
PASSWORD="${KUBOSHOW_HOTSPOT_PASSWORD:-}"
REMOVE=0

while [ $# -gt 0 ]; do
    case "$1" in
        --ssid) SSID="${2:?--ssid needs a value}"; shift 2 ;;
        --password) PASSWORD="${2:?--password needs a value}"; shift 2 ;;
        --remove) REMOVE=1; shift ;;
        -h|--help) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
done

command -v nmcli >/dev/null || { echo "NetworkManager (nmcli) is required" >&2; exit 1; }
[ "$(id -u)" -eq 0 ] || { echo "run it with sudo" >&2; exit 1; }

if nmcli -t -f NAME connection show | grep -qx "$NAME"; then
    nmcli connection delete "$NAME" >/dev/null
fi
if [ "$REMOVE" -eq 1 ]; then
    echo "hotspot removed"
    exit 0
fi

if [ -z "$PASSWORD" ]; then
    read -rsp "Hotspot password (8 to 63 characters): " PASSWORD
    echo
fi
if [ "${#PASSWORD}" -lt 8 ] || [ "${#PASSWORD}" -gt 63 ]; then
    echo "the password must have 8 to 63 characters" >&2
    exit 1
fi

nmcli connection add type wifi ifname "$IFACE" con-name "$NAME" ssid "$SSID" \
    mode ap 802-11-wireless.band bg \
    wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$PASSWORD" \
    ipv4.method shared ipv4.addresses 10.42.0.1/24 ipv6.method disabled \
    connection.autoconnect yes connection.autoconnect-priority -100 >/dev/null

echo "hotspot '$SSID' created on $IFACE; the desk will be at http://10.42.0.1:8090"
echo "bring it up now with: sudo nmcli connection up $NAME   (this drops the current Wi-Fi link)"

#!/usr/bin/env bash
# Tune a Raspberry Pi (Raspberry Pi OS, NetworkManager) for running the KuboShow desk and nothing else.
#
#   sudo ./optimize.sh [--dry-run] [--undo]
#
# What it does (all of it reversible with --undo, and safe to run twice):
#   * CPU governor "performance" at every boot (the default "ondemand" ramps up late and costs frame time).
#   * Wi-Fi power saving off, so the phone/tablet control surface does not stall.
#   * Turns off units a headless show machine does not use: Bluetooth, apt/man-db/e2scrub timers,
#     udisks2 (desktop automounting), cloud-init after first boot, and the wait for "network online"
#     (~6 s of boot; the desk re-reads its addresses every few seconds, so it copes with a late network).
# It does not touch avahi (kshow.local), NetworkManager, SSH, fstrim, the EEPROM updater or the kuboshow service.
set -euo pipefail

DRY=0
UNDO=0
for arg in "$@"; do
    case "$arg" in
        --dry-run) DRY=1 ;;
        --undo) UNDO=1 ;;
        -h|--help) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "unknown option: $arg" >&2; exit 2 ;;
    esac
done

if [ "$DRY" -eq 0 ] && [ "$(id -u)" -ne 0 ]; then
    echo "run as root: sudo $0 $*   (or add --dry-run to only list the steps)" >&2
    exit 1
fi

TMPFILES=/etc/tmpfiles.d/kuboshow-cpu.conf
NMCONF=/etc/NetworkManager/conf.d/kuboshow-wifi.conf
CLOUD_OFF=/etc/cloud/cloud-init.disabled
# Disabled (not masked) so --undo and apt upgrades behave. wait-online is masked: other units pull it in.
DISABLE_UNITS=(bluetooth.service apt-daily.timer apt-daily-upgrade.timer man-db.timer e2scrub_all.timer udisks2.service)
MASK_UNITS=(NetworkManager-wait-online.service)

run() {
    echo "+ $*"
    [ "$DRY" -eq 1 ] || "$@"
}

has_unit() {
    systemctl list-unit-files "$1" --no-legend 2>/dev/null | grep -q .
}

write_file() {  # write_file PATH  (content on stdin)
    local path="$1" content
    content="$(cat)"
    echo "+ write $path"
    if [ "$DRY" -eq 0 ]; then
        mkdir -p "$(dirname "$path")"
        printf '%s\n' "$content" > "$path"
    fi
}

set_governor() {
    local gov="$1" file
    for file in /sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_governor; do
        [ -e "$file" ] || continue
        echo "+ $file <- $gov"
        [ "$DRY" -eq 1 ] || echo "$gov" > "$file"
    done
}

if [ "$UNDO" -eq 0 ]; then
    write_file "$TMPFILES" <<'EOF'
# KuboShow: keep the CPU at full speed for steady frame times
w /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor - - - - performance
EOF
    set_governor performance

    write_file "$NMCONF" <<'EOF'
# KuboShow: no Wi-Fi power saving (2 = disable), avoids stalls on the control surface
[connection]
wifi.powersave = 2
EOF
    run systemctl reload NetworkManager

    for unit in "${DISABLE_UNITS[@]}"; do
        if has_unit "$unit"; then run systemctl disable --now "$unit"; else echo "- $unit not present, skipped"; fi
    done
    for unit in "${MASK_UNITS[@]}"; do
        if has_unit "$unit"; then run systemctl mask "$unit"; else echo "- $unit not present, skipped"; fi
    done
    if [ -d /etc/cloud ]; then run touch "$CLOUD_OFF"; fi
    echo "done. Reboot once to apply the boot-time changes (the CPU governor is already active)."
else
    set_governor ondemand
    run rm -f "$TMPFILES" "$NMCONF"
    run systemctl reload NetworkManager
    for unit in "${MASK_UNITS[@]}"; do
        if has_unit "$unit"; then run systemctl unmask "$unit"; fi
    done
    for unit in "${DISABLE_UNITS[@]}"; do
        if has_unit "$unit"; then run systemctl enable "$unit"; fi
    done
    run rm -f "$CLOUD_OFF"
    echo "restored. Reboot once to bring the units back."
fi

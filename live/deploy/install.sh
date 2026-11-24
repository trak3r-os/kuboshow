#!/usr/bin/env bash
set -euo pipefail

# Defaults
START_MODE="shader"
OUTPUT_MODE="1280x720"
DATA_DIR="${HOME}/kuboshow-data"
VENV_DIR="${HOME}/kuboshow-shader"
UNINSTALL=false

# Show help
usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Options:
  --start video|shader  Startup mode (default: shader)
  --mode WxH            Output resolution (default: 1280x720; e.g. 800x600)
  --data DIR            Data directory (default: \$HOME/kuboshow-data)
  --venv DIR            Virtual environment directory (default: \$HOME/kuboshow-shader)
  --uninstall           Uninstall the systemd service
  -h, --help            Show this help

Examples:
  $(basename "$0") --start video --data /mnt/usb/kuboshow-data
  $(basename "$0") --uninstall
EOF
}

# Refuse to run as root
if [[ $EUID -eq 0 ]]; then
    echo "Error: run this script as a normal user (without sudo)." >&2
    exit 1
fi

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --start)
            if [[ $# -lt 2 ]]; then
                echo "Error: --start needs an argument (video|shader)" >&2
                exit 1
            fi
            START_MODE="$2"
            if [[ "$START_MODE" != "video" && "$START_MODE" != "shader" ]]; then
                echo "Error: --start must be 'video' or 'shader'" >&2
                exit 1
            fi
            shift 2
            ;;
        --mode)
            if [[ -z "${2:-}" || ! "$2" =~ ^[0-9]+x[0-9]+$ ]]; then
                echo "Error: --mode needs WIDTHxHEIGHT, for example 800x600" >&2
                exit 1
            fi
            OUTPUT_MODE="$2"
            shift 2
            ;;
        --data)
            if [[ $# -lt 2 ]]; then
                echo "Error: --data needs an argument" >&2
                exit 1
            fi
            DATA_DIR="$2"
            shift 2
            ;;
        --venv)
            if [[ $# -lt 2 ]]; then
                echo "Error: --venv needs an argument" >&2
                exit 1
            fi
            VENV_DIR="$2"
            shift 2
            ;;
        --uninstall)
            UNINSTALL=true
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Error: unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

# Resolve RIG_DIR: the script is in live/deploy/, rig.py in live/
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RIG_DIR="$(dirname "$SCRIPT_DIR")"

# Escape special characters for sed with the | delimiter: \ | &
escape_sed() {
    local s="$1"
    # Escape backslash, pipe and ampersand
    s="${s//\\/\\\\}"
    s="${s//|/\\|}"
    s="${s//&/\\&}"
    printf '%s' "$s"
}

# --- UNINSTALL ---
if [[ "$UNINSTALL" == true ]]; then
    echo "Uninstalling the kuboshow service..."

    # Disable and stop the service (|| true so a missing service is not an error)
    sudo systemctl disable --now kuboshow.service 2>/dev/null || true

    # Remove the unit file
    if [[ -f /etc/systemd/system/kuboshow.service ]]; then
        sudo rm -f /etc/systemd/system/kuboshow.service
        echo "Unit file removed."
    else
        echo "The unit file does not exist, nothing to remove."
    fi

    # Reload systemd
    sudo systemctl daemon-reload

    echo "Uninstall complete."
    exit 0
fi

# --- INSTALL ---

echo "Installing the kuboshow service..."

# 1. Check that systemctl exists
if ! command -v systemctl &> /dev/null; then
    echo "Error: systemctl not found. Is this a systemd system?" >&2
    exit 1
fi

# 2. Check that rig.py exists
if [[ ! -f "$RIG_DIR/rig.py" ]]; then
    echo "Error: $RIG_DIR/rig.py not found" >&2
    echo "Make sure the script is in live/deploy/ and rig.py in live/" >&2
    exit 1
fi

# 3. Check that the virtual environment exists
VENV_PY="$VENV_DIR/bin/python"
if [[ ! -x "$VENV_PY" ]]; then
    echo "Error: no Python interpreter found at $VENV_PY" >&2
    echo ""
    echo "Create the environment with the commands in the Shaderbang section of the README (apt install ... and pip install PyOpenGL Pillow shaderbang)," >&2
    echo "or point to another one with --venv DIR. Expected: $VENV_PY" >&2
    exit 1
fi

# 4. Check and add the required groups: video, render, audio, input, gpio
REQUIRED_GROUPS=("video" "render" "audio" "input" "gpio")
NEED_RESTART=false

for group in "${REQUIRED_GROUPS[@]}"; do
    # Does the group exist on this system?
    if getent group "$group" &> /dev/null; then
        # Is the user already in the group?
        if ! id -nG "$USER" | grep -qw "$group"; then
            echo "Adding user '$USER' to group '$group'..."
            sudo usermod -aG "$group" "$USER"
            NEED_RESTART=true
        fi
    else
        echo "Note: group '$group' does not exist on this system, skipping."
    fi
done

if [[ "$NEED_RESTART" == true ]]; then
    echo ""
    echo "WARNING: groups were added to the user. Log out and back in" >&2
    echo "       (or reboot the Raspberry Pi) for the change to take effect." >&2
    echo "       The service will be installed, but it may fail until then." >&2
    echo ""
fi

# 5. Create the data directory if missing
if [[ ! -d "$DATA_DIR" ]]; then
    echo "Creating data directory: $DATA_DIR"
    mkdir -p "$DATA_DIR"
fi

# 6. Generate the systemd service file
SERVICE_FILE="/etc/systemd/system/kuboshow.service"
TEMPLATE_FILE="$RIG_DIR/deploy/kuboshow.service.in"

# Check that the template exists
if [[ ! -f "$TEMPLATE_FILE" ]]; then
    echo "Error: template $TEMPLATE_FILE not found" >&2
    exit 1
fi

# Escape variables for sed
ESC_USER="$(escape_sed "$USER")"
ESC_RIG_DIR="$(escape_sed "$RIG_DIR")"
ESC_DATA_DIR="$(escape_sed "$DATA_DIR")"
ESC_VENV_PY="$(escape_sed "$VENV_PY")"
ESC_START="$(escape_sed "$START_MODE")"
ESC_MODE="$(escape_sed "$OUTPUT_MODE")"

# Fill the template placeholders; sed uses the | delimiter because paths contain /
sed -e "s|@USER@|$ESC_USER|g" \
    -e "s|@RIG_DIR@|$ESC_RIG_DIR|g" \
    -e "s|@DATA_DIR@|$ESC_DATA_DIR|g" \
    -e "s|@MODE@|$ESC_MODE|g" \
    -e "s|@VENV_PY@|$ESC_VENV_PY|g" \
    -e "s|@START@|$ESC_START|g" \
    "$TEMPLATE_FILE" | sudo tee "$SERVICE_FILE" > /dev/null

echo "Service file installed at $SERVICE_FILE"

# 7. Reload systemd and enable the service
sudo systemctl daemon-reload
sudo systemctl enable --now kuboshow.service

# 8. Wait and show the status
sleep 3
echo ""
echo "Service status:"
systemctl --no-pager --lines=5 status kuboshow.service || true

# 9. Show the access URL
IP_ADDR=$(hostname -I | awk '{print $1}')
if [[ -n "$IP_ADDR" ]]; then
    echo ""
    echo "Web access: http://$IP_ADDR:8079"
fi

echo ""
echo "To follow the logs live:"
echo "  journalctl -u kuboshow -f"

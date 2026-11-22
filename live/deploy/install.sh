#!/usr/bin/env bash
set -euo pipefail

# Configuración por defecto
START_MODE="shader"
OUTPUT_MODE="1280x720"
DATA_DIR="${HOME}/kuboshow-data"
VENV_DIR="${HOME}/kuboshow-shader"
UNINSTALL=false

# Función para mostrar ayuda
usage() {
    cat <<EOF
Uso: $(basename "$0") [OPCIONES]

Opciones:
  --start video|shader  Modo de arranque (por defecto: shader)
  --mode WxH            Output resolution (default: 1280x720; e.g. 800x600)
  --data DIR            Directorio de datos (por defecto: \$HOME/kuboshow-data)
  --venv DIR            Directorio del entorno virtual (por defecto: \$HOME/kuboshow-shader)
  --uninstall           Desinstalar el servicio systemd
  -h, --help            Mostrar esta ayuda

Ejemplos:
  $(basename "$0") --start video --data /mnt/usb/kuboshow-data
  $(basename "$0") --uninstall
EOF
}

# Verificar que no se ejecute como root
if [[ $EUID -eq 0 ]]; then
    echo "Error: Ejecuta este script como usuario normal (sin sudo)." >&2
    exit 1
fi

# Parsear argumentos
while [[ $# -gt 0 ]]; do
    case $1 in
        --start)
            if [[ $# -lt 2 ]]; then
                echo "Error: --start requiere un argumento (video|shader)" >&2
                exit 1
            fi
            START_MODE="$2"
            if [[ "$START_MODE" != "video" && "$START_MODE" != "shader" ]]; then
                echo "Error: --start debe ser 'video' o 'shader'" >&2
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
                echo "Error: --data requiere un argumento" >&2
                exit 1
            fi
            DATA_DIR="$2"
            shift 2
            ;;
        --venv)
            if [[ $# -lt 2 ]]; then
                echo "Error: --venv requiere un argumento" >&2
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
            echo "Error: Opción desconocida: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

# Resolver RIG_DIR: el script está en live/deploy/, rig.py en live/
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RIG_DIR="$(dirname "$SCRIPT_DIR")"

# Función para escapar caracteres especiales para sed (delimitador |)
# Escapa: | & \ y espacios (aunque sed maneja espacios, es bueno ser explícito si se usa en contexto complejo)
# Para sed con delimitador |, necesitamos escapar: \ | &
escape_sed() {
    local s="$1"
    # Escapar backslash, pipe y ampersand
    s="${s//\\/\\\\}"
    s="${s//|/\\|}"
    s="${s//&/\\&}"
    printf '%s' "$s"
}

# --- MODO DESINSTALACIÓN ---
if [[ "$UNINSTALL" == true ]]; then
    echo "Desinstalando servicio kuboshow..."

    # Deshabilitar y detener el servicio (|| true para no fallar si no existe)
    sudo systemctl disable --now kuboshow.service 2>/dev/null || true

    # Borrar el archivo de unidad
    if [[ -f /etc/systemd/system/kuboshow.service ]]; then
        sudo rm -f /etc/systemd/system/kuboshow.service
        echo "Archivo de unidad eliminado."
    else
        echo "El archivo de unidad no existe, nada que borrar."
    fi

    # Recargar systemd
    sudo systemctl daemon-reload

    echo "Desinstalación completada."
    exit 0
fi

# --- MODO INSTALACIÓN ---

echo "Instalando servicio kuboshow..."

# 1. Verificar que systemctl existe
if ! command -v systemctl &> /dev/null; then
    echo "Error: systemctl no encontrado. ¿Estás en un sistema con systemd?" >&2
    exit 1
fi

# 2. Verificar que rig.py existe
if [[ ! -f "$RIG_DIR/rig.py" ]]; then
    echo "Error: No se encontró $RIG_DIR/rig.py" >&2
    echo "Asegúrate de que el script esté en live/deploy/ y rig.py en live/" >&2
    exit 1
fi

# 3. Verificar que el entorno virtual existe
VENV_PY="$VENV_DIR/bin/python"
if [[ ! -x "$VENV_PY" ]]; then
    echo "Error: No se encontró el intérprete Python en $VENV_PY" >&2
    echo ""
    echo "Crea el entorno con los comandos de la sección Shaderbang del README (apt install ... y pip install PyOpenGL Pillow shaderbang)," >&2
    echo "o indica otro con --venv DIR. Esperado: $VENV_PY" >&2
    exit 1
fi

# 4. Verificar y añadir grupos necesarios
# Grupos requeridos: video, render, audio, input, gpio
REQUIRED_GROUPS=("video" "render" "audio" "input" "gpio")
NEED_RESTART=false

for group in "${REQUIRED_GROUPS[@]}"; do
    # Verificar si el grupo existe en el sistema
    if getent group "$group" &> /dev/null; then
        # Verificar si el usuario ya pertenece al grupo
        if ! id -nG "$USER" | grep -qw "$group"; then
            echo "Añadiendo usuario '$USER' al grupo '$group'..."
            sudo usermod -aG "$group" "$USER"
            NEED_RESTART=true
        fi
    else
        echo "Nota: El grupo '$group' no existe en este sistema, se omite."
    fi
done

if [[ "$NEED_RESTART" == true ]]; then
    echo ""
    echo "AVISO: Se han añadido grupos al usuario. Es necesario reiniciar la sesión" >&2
    echo "       (o reiniciar la Raspberry Pi) para que los cambios surtan efecto." >&2
    echo "       El servicio se instalará, pero puede fallar hasta reiniciar." >&2
    echo ""
fi

# 5. Crear directorio de datos si no existe
if [[ ! -d "$DATA_DIR" ]]; then
    echo "Creando directorio de datos: $DATA_DIR"
    mkdir -p "$DATA_DIR"
fi

# 6. Generar el archivo de servicio systemd
SERVICE_FILE="/etc/systemd/system/kuboshow.service"
TEMPLATE_FILE="$RIG_DIR/deploy/kuboshow.service.in"

# Verificar que la plantilla existe
if [[ ! -f "$TEMPLATE_FILE" ]]; then
    echo "Error: No se encontró la plantilla $TEMPLATE_FILE" >&2
    exit 1
fi

# Escapar variables para sed
ESC_USER="$(escape_sed "$USER")"
ESC_RIG_DIR="$(escape_sed "$RIG_DIR")"
ESC_DATA_DIR="$(escape_sed "$DATA_DIR")"
ESC_VENV_PY="$(escape_sed "$VENV_PY")"
ESC_START="$(escape_sed "$START_MODE")"
ESC_MODE="$(escape_sed "$OUTPUT_MODE")"

# Sustituir marcadores en la plantilla
# Usamos sed con delimitador | para evitar conflictos con / en las rutas
sed -e "s|@USER@|$ESC_USER|g" \
    -e "s|@RIG_DIR@|$ESC_RIG_DIR|g" \
    -e "s|@DATA_DIR@|$ESC_DATA_DIR|g" \
    -e "s|@MODE@|$ESC_MODE|g" \
    -e "s|@VENV_PY@|$ESC_VENV_PY|g" \
    -e "s|@START@|$ESC_START|g" \
    "$TEMPLATE_FILE" | sudo tee "$SERVICE_FILE" > /dev/null

echo "Archivo de servicio instalado en $SERVICE_FILE"

# 7. Recargar systemd y habilitar el servicio
sudo systemctl daemon-reload
sudo systemctl enable --now kuboshow.service

# 8. Esperar y mostrar estado
sleep 3
echo ""
echo "Estado del servicio:"
systemctl --no-pager --lines=5 status kuboshow.service || true

# 9. Mostrar URL de acceso
IP_ADDR=$(hostname -I | awk '{print $1}')
if [[ -n "$IP_ADDR" ]]; then
    echo ""
    echo "Acceso web: http://$IP_ADDR:8079"
fi

echo ""
echo "Para ver los logs en tiempo real:"
echo "  journalctl -u kuboshow -f"

#!/usr/bin/env bash
set -euo pipefail

python=${1:-python3}
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export EGL_PLATFORM=${EGL_PLATFORM:-surfaceless}
export LIBGL_ALWAYS_SOFTWARE=${LIBGL_ALWAYS_SOFTWARE:-1}
export LP_NUM_THREADS=${LP_NUM_THREADS:-2}

captures=$(mktemp -d)
trap 'rm -rf -- "$captures"' EXIT

"$python" tools/glcheck.py neon.glsl shaders/*.glsl
TMPDIR="$captures" "$python" tools/glrender.py
"$python" tools/gldecks.py --solo b,c,d,e --salida "$captures"
"$python" tools/glchannels.py --solo a,b,c,f,g --salida "$captures"
"$python" tools/globject.py --salida "$captures"
"$python" tools/gltext.py --salida "$captures"
"$python" tools/glbrand.py --salida "$captures"
"$python" tools/glreal.py
"$python" tools/glreal.py --desktop
"$python" tools/glpreview.py
"$python" tools/glscenes.py
"$python" tools/glscenes.py --default
"$python" tools/glquality.py
"$python" tools/glpost.py
"$python" tools/glcontent.py
"$python" tools/glclips.py
"$python" tools/glproyeccion.py
"$python" tools/glzones.py
"$python" tools/glzone_calibration.py
"$python" tools/glzoneacts.py
"$python" tools/gldual.py
"$python" tools/glcreatures.py
"$python" tools/glcamera.py cam_plain cam_fire cam_touch_house --out "$captures"
"$python" tools/glwarplut.py warplut

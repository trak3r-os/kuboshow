#!/usr/bin/env python3
"""
make_demo.py - Generate demo textures and animation for ShaderDesk.

Usage:
    make_demo.py <output_directory> [--force]

Creates:
    cobre.ppm    - 128x128 seamless copper ridges texture
    cian.ppm     - 128x128 seamless woven turquoise diagonals texture
    orbita.mp4   - 480x270 4s 25fps loopable H264 animation

Textures are high-contrast, seamless-ish, and designed for real-time use.
Animation uses ffmpeg lavfi geq filter for efficient GPU-friendly rendering.
No third-party Python dependencies; uses only standard library and ffmpeg.
"""

import os
import sys
import subprocess
import shutil
from math import sin, cos, pi, sqrt, floor

def write_ppm(filename, width, height, data):
    """Write P6 binary PPM file."""
    with open(filename, 'wb') as f:
        f.write(f"P6\n{width} {height}\n255\n".encode())
        for y in range(height):
            for x in range(width):
                r, g, b = data[y][x]
                f.write(bytes([r, g, b]))

def generate_cobre():
    """Generate copper ridges texture."""
    size = 128
    data = [[(0, 0, 0) for _ in range(size)] for _ in range(size)]
    scale = 8.0
    for y in range(size):
        for x in range(size):
            nx = x / size * scale
            ny = y / size * scale
            # Rippling copper effect
            n = sin(nx * 2 * pi) * cos(ny * 2 * pi) * 0.5 + 0.5
            n = n * 0.8 + 0.2
            # Copper color gradient
            r = int(180 * n + 50)
            g = int(120 * n + 30)
            b = int(50 * n + 10)
            r = min(255, max(0, r))
            g = min(255, max(0, g))
            b = min(255, max(0, b))
            data[y][x] = (r, g, b)
    return data

def generate_cian():
    """Generate woven turquoise diagonals texture."""
    size = 128
    data = [[(0, 0, 0) for _ in range(size)] for _ in range(size)]
    scale = 6.0
    for y in range(size):
        for x in range(size):
            nx = x / size * scale
            ny = y / size * scale
            # Diagonal weaving pattern
            n = sin((nx + ny) * pi) * 0.5 + 0.5
            n = n * 0.7 + 0.3
            # Turquoise color
            r = int(30 * n)
            g = int(180 * n + 50)
            b = int(150 * n + 50)
            r = min(255, max(0, r))
            g = min(255, max(0, g))
            b = min(255, max(0, b))
            data[y][x] = (r, g, b)
    return data

def generate_orbita(output_dir):
    """Generate loopable animation using ffmpeg."""
    output_file = os.path.join(output_dir, "orbita.mp4")
    duration = 4  # seconds
    fps = 25
    width, height = 480, 270

    # Use ffmpeg lavfi geq filter for animated pattern
    cmd = [
        "ffmpeg",
        "-y",  # Overwrite if forced
        "-f", "lavfi",
        "-i", f"color=c=black:s={width}x{height}:d={duration}:r={fps}",
        "-filter_complex",
        f"""
        [0:v]geq=
        r='if(lt(sin((X/W+T)*2*PI)*sin((Y/H+T)*2*PI),0), 255*abs(sin((X/W+Y/H+T)*PI)), 0)':
        g='if(lt(sin((X/W+T)*2*PI)*sin((Y/H+T)*2*PI),0), 180*abs(sin((X/W+Y/H+T)*PI)), 50)':
        b='if(lt(sin((X/W+T)*2*PI)*sin((Y/H+T)*2*PI),0), 150*abs(sin((X/W+Y/H+T)*PI)), 80)',
        format=pix_fmts=yuv420p
        """,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-tune", "animation",
        "-movflags", "+faststart",
        "-pix_fmt", "yuv420p",
        output_file
    ]

    try:
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as e:
        print(f"ffmpeg failed: {e.stderr.decode()}", file=sys.stderr)
        raise
    except FileNotFoundError:
        print("ffmpeg not found. Please install ffmpeg.", file=sys.stderr)
        raise

def main():
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        sys.exit(1)

    output_dir = sys.argv[1]
    force = "--force" in sys.argv

    if not os.path.isdir(output_dir):
        print(f"Output directory does not exist: {output_dir}", file=sys.stderr)
        sys.exit(1)

    # Check for existing files
    files_to_create = ["cobre.ppm", "cian.ppm", "orbita.mp4"]
    existing_files = [f for f in files_to_create if os.path.exists(os.path.join(output_dir, f))]

    if existing_files and not force:
        print("Existing files found. Use --force to overwrite:", file=sys.stderr)
        for f in existing_files:
            print(f"  {f}", file=sys.stderr)
        sys.exit(1)

    # Generate textures
    write_ppm(os.path.join(output_dir, "cobre.ppm"), 128, 128, generate_cobre())
    write_ppm(os.path.join(output_dir, "cian.ppm"), 128, 128, generate_cian())

    # Generate animation
    generate_orbita(output_dir)

    print(f"Demo files created in: {output_dir}")

if __name__ == "__main__":
    main()

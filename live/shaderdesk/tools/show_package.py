#!/usr/bin/env python3
"""Offline UX for existing package functions: build, verify, restore show packages."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Standard sys.path trick to import from parent package directory
_SCRIPT_DIR = Path(__file__).resolve().parent
_PARENT_DIR = _SCRIPT_DIR.parent

if str(_PARENT_DIR) not in sys.path:
    sys.path.insert(0, str(_PARENT_DIR))

try:
    from model import validate as validate_show
    from video_library import ClipLibrary
    from song_library import SongLibrary
    import brand_assets
    import user_images
    from portable_show import build_package, verify_package, restore_package, PackageError
except ImportError as e:
    print(f"Error importing required modules: {e}", file=sys.stderr)
    sys.exit(1)

def build(args: argparse.Namespace) -> int:
    """Build a show package from JSON and data directory."""
    out_zip = Path(args.out_zip)
    if out_zip.exists():
        print(f"error: output file already exists: {out_zip}", file=sys.stderr)
        return 1

    data_dir = Path(args.data)
    if not data_dir.is_dir():
        print(f"error: data directory does not exist: {data_dir}", file=sys.stderr)
        return 1

    try:
        with open(args.show_json, 'r', encoding='utf-8') as f:
            doc = json.load(f)
        validate_show(doc)

        notes = None
        if args.notes:
            with open(args.notes, 'r', encoding='utf-8') as f:
                notes = f.read()
            if len(notes.encode('utf-8')) > 65536:
                print("error: notes file exceeds maximum size (64KB)", file=sys.stderr)
                return 1

        brand_assets.set_dir(data_dir / "brand")
        user_images.set_dir(data_dir / "images")
        clip_lib = ClipLibrary(data_dir)
        song_lib = SongLibrary(data_dir / "songs")
        build_package(doc, clip_lib, song_lib, out_zip, setup_notes=notes)
        return 0
    except (PackageError, ValueError, OSError, json.JSONDecodeError) as e:
        print(f"error: {str(e)}", file=sys.stderr)
        return 1

def verify(args: argparse.Namespace) -> int:
    """Verify a show package."""
    try:
        manifest = verify_package(Path(args.zip))
        for name, member in sorted(manifest["members"].items()):
            print(f"{name} ({member['size']} bytes)")
        print("OK")
        return 0
    except (PackageError, ValueError, OSError) as e:
        print(f"error: {str(e)}", file=sys.stderr)
        return 1

def restore(args: argparse.Namespace) -> int:
    """Restore a show package to destination."""
    try:
        result = restore_package(Path(args.zip), Path(args.dest))
        for name in result["restored"]:
            print(f"restored: {name}")
        return 0
    except (PackageError, ValueError, OSError) as e:
        print(f"error: {str(e)}", file=sys.stderr)
        return 1

def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest='command', required=True)

    build_parser = subparsers.add_parser('build', help='Build a show package')
    build_parser.add_argument('show_json', help='Show JSON file')
    build_parser.add_argument('out_zip', help='Output ZIP file')
    build_parser.add_argument('--data', required=True, help='Data directory')
    build_parser.add_argument('--notes', help='Optional notes file (max 64KB)')
    build_parser.set_defaults(func=build)

    verify_parser = subparsers.add_parser('verify', help='Verify a show package')
    verify_parser.add_argument('zip', help='ZIP file to verify')
    verify_parser.set_defaults(func=verify)

    restore_parser = subparsers.add_parser('restore', help='Restore a show package')
    restore_parser.add_argument('zip', help='ZIP file to restore')
    restore_parser.add_argument('dest', help='Destination directory')
    restore_parser.set_defaults(func=restore)

    args = parser.parse_args()
    return args.func(args)

if __name__ == '__main__':
    sys.exit(main())

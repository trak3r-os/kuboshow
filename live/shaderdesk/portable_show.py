"""portable_show.py — validated portable show snapshot for KuboShow.

Builds a ZIP containing:
  - show.json           (validated show document, via model.validate)
  - media/<name>        (managed local clips from ClipLibrary)
  - songs/<id>.<ext>    (optional song from SongLibrary, plus sidecar metadata)
  - songs/<id>.json     (song sidecar metadata, verbatim)
  - brand/logos/<id>.*  (uploaded logos the show uses: model and outlines, see brand_assets)
  - brand/fonts/<id>.json (uploaded fonts the show uses)
  - images/<id>.png|jpg (uploaded pictures the show uses, see user_images)
  - setup_notes.txt     (optional operator notes)
  - manifest.json       (SHA256 of every member + archive metadata)

Verification / recovery:
  - verify_package(path) checks manifest, sizes, member names, and SHA256,
    re-validates show.json, and confirms every referenced clip/song is present.
  - restore_package(path, dest) preflights all targets before writing anything,
    then restores files one-by-one via validated paths (no extractall). It
    refuses traversal, symlinks, duplicates, oversized members, and mismatched
    hashes. On failure it removes files created by this call.

Limitations (disclosed):
  - Restore does not re-apply show state to a live KuboShow instance; it only
    materializes files. Callers must load show.json via KuboShow's project/load
    API and re-register clips/songs through ClipLibrary/SongLibrary.
  - Song sidecar metadata is copied verbatim; SongLibrary re-reads it on load.
  - No streaming decompression; members are read fully into memory, bounded by
    MAX_MEMBER_BYTES and MAX_TOTAL_BYTES.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
import zipfile
from pathlib import Path

import brand_assets
import catalog
import user_images
from model import validate as validate_show


# ---- bounds ----------------------------------------------------------------
MAX_MEMBER_BYTES = 64 * 1024 * 1024          # 64 MB per member
MAX_TOTAL_BYTES = 512 * 1024 * 1024         # 512 MB total uncompressed
MAX_MEMBERS = 4096
MAX_NAME_LEN = 128
MAX_SETUP_NOTES_BYTES = 64 * 1024           # 64 KB
SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")
SAFE_MEMBER_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
ZIP_MAGIC = b"PK\x03\x04"
MANIFEST_FORMAT = "kuboshow-portable-v2"


class PackageError(ValueError):
    pass


# ---- helpers --------------------------------------------------------------
def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_member_name(name: str) -> str:
    if not isinstance(name, str) or not name:
        raise PackageError("empty member name")
    if len(name) > MAX_NAME_LEN:
        raise PackageError("member name too long: %r" % name)
    if name.startswith("/") or "\\" in name:
        raise PackageError("unsafe member path: %r" % name)
    if not SAFE_MEMBER_RE.match(name):
        raise PackageError("invalid member name: %r" % name)
    parts = name.split("/")
    for p in parts:
        if p == "" or p == "." or p == "..":
            raise PackageError("unsafe member segment: %r" % p)
        if not SAFE_SEGMENT_RE.match(p):
            raise PackageError("invalid member segment: %r" % p)
    return name


def _read_bounded(fp, limit: int) -> bytes:
    data = fp.read(limit + 1)
    if len(data) > limit:
        raise PackageError("member exceeds %d bytes" % limit)
    return data


def _collect_clip_names(doc: dict) -> list[str]:
    names: set[str] = set()

    base = doc.get("base") or {}
    clip = base.get("clip")
    if isinstance(clip, str) and clip:
        names.add(clip)

    for scene in doc.get("scenes", []) or []:
        sbase = scene.get("base") or {}
        clip = sbase.get("clip")
        if isinstance(clip, str) and clip:
            names.add(clip)

    for entry in [doc, *doc.get("scenes", [])]:
        for layer in entry.get("layers", []):
            clip = layer.get("params", {}).get("clip")
            if layer.get("source") == "live" and isinstance(clip, str) and clip:
                names.add(clip)

    for pad in (doc.get("performance") or {}).get("pads", []):
        clip = pad.get("clip")
        if isinstance(clip, str) and clip:
            names.add(clip)

    for track in doc.get("tracks", []) or []:
        if track.get("param") == "clip":
            for key in track.get("keys", []) or []:
                v = key.get("value")
                if isinstance(v, str) and v:
                    names.add(v)

    for output in doc.get("outputs", []):
        for zone in output.get("zones", []):
            for act in zone.get("acts", []):
                if act.get("content") == "video" and act.get("media"):
                    names.add(act["media"])

    return sorted(names)


def _brand_members(doc: dict) -> list[tuple[str, str, str, str]]:
    """(member name, kind, id, suffix) of every uploaded logo and font file the show needs."""
    out = []
    for kind, ids in brand_assets.used_ids(doc).items():
        for ident in ids:
            for suffix in ((".json", ".obj") if kind == "logos" else (".json",)):
                out.append(("brand/%s/%s%s" % (kind, ident, suffix), kind, ident, suffix))
    return out


def _atomic_write(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(target.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ---- build ----------------------------------------------------------------
def build_package(
    show_doc: dict,
    clips,
    songs,
    out_path: str | os.PathLike,
    setup_notes: str | None = None,
) -> Path:
    """Create a validated portable show snapshot ZIP."""
    doc = validate_show(show_doc)
    show_json = json.dumps(doc, ensure_ascii=False, indent=2).encode("utf-8")

    members: dict[str, bytes] = {"show.json": show_json}

    # Clips referenced by the show.
    for name in _collect_clip_names(doc):
        _safe_member_name("media/" + name)
        path = clips.resolve(name)
        if path is None:
            raise PackageError("clip not found: %r" % name)
        p = Path(path)
        if not p.is_file() or p.is_symlink():
            raise PackageError("clip is not a regular file: %r" % name)
        data = p.read_bytes()
        if len(data) > MAX_MEMBER_BYTES:
            raise PackageError("clip too large: %r" % name)
        members["media/" + name] = data

    # Optional song.
    song_doc = doc.get("song")
    if song_doc:
        sid = song_doc.get("id")
        if not isinstance(sid, str) or not SAFE_SEGMENT_RE.match(sid):
            raise PackageError("invalid song id: %r" % sid)
        meta = songs.get(sid)
        if meta is None:
            raise PackageError("song not found: %r" % sid)
        path = songs.resolve(sid)
        if path is None:
            raise PackageError("song path missing: %r" % sid)
        p = Path(path)
        if not p.is_file() or p.is_symlink():
            raise PackageError("song is not a regular file: %r" % sid)
        data = p.read_bytes()
        if len(data) > MAX_MEMBER_BYTES:
            raise PackageError("song too large: %r" % sid)
        suffix = p.suffix
        members["songs/" + sid + suffix] = data

        sidecar = songs._sidecar_path(sid)
        if sidecar is not None:
            sp = Path(sidecar)
            if sp.is_file() and not sp.is_symlink():
                sidecar_data = sp.read_bytes()
                if len(sidecar_data) > MAX_MEMBER_BYTES:
                    raise PackageError("song sidecar too large: %r" % sid)
                members["songs/" + sid + ".json"] = sidecar_data

    # Uploaded logos and fonts.
    for member, kind, ident, suffix in _brand_members(doc):
        folder = brand_assets.directory()
        p = folder / kind / (ident + suffix) if folder is not None else None
        if p is None or not p.is_file() or p.is_symlink():
            raise PackageError("%s not found: %r" % (brand_assets.KINDS[kind]["what"], ident))
        if p.stat().st_size > brand_assets.MAX_FILE:
            raise PackageError("file too large: %r" % ident)
        members[member] = p.read_bytes()

    # Uploaded pictures.
    stored = catalog.user_images()
    for ident in user_images.used_ids(doc):
        p = Path(stored[ident]) if ident in stored else None
        if p is None:
            raise PackageError("picture not found: %r" % ident)
        if p.stat().st_size > user_images.MAX_FILE:
            raise PackageError("file too large: %r" % ident)
        members["images/" + p.name] = p.read_bytes()

    # Setup notes.
    if setup_notes is not None:
        if not isinstance(setup_notes, str):
            raise PackageError("setup_notes must be a string")
        notes = setup_notes.encode("utf-8")
        if len(notes) > MAX_SETUP_NOTES_BYTES:
            raise PackageError("setup_notes exceeds %d bytes" % MAX_SETUP_NOTES_BYTES)
        members["setup_notes.txt"] = notes

    # Manifest.
    manifest = {
        "format": MANIFEST_FORMAT,
        "showName": doc.get("name"),
        "members": {
            name: {"size": len(data), "sha256": _sha256(data)}
            for name, data in members.items()
        },
    }
    members["manifest.json"] = json.dumps(
        manifest, ensure_ascii=False, indent=2
    ).encode("utf-8")

    total = sum(len(d) for d in members.values())
    if total > MAX_TOTAL_BYTES:
        raise PackageError("snapshot exceeds %d bytes" % MAX_TOTAL_BYTES)
    if len(members) > MAX_MEMBERS:
        raise PackageError("too many members")

    out = Path(out_path)
    if out.exists() or out.is_symlink():
        raise PackageError("output path already exists: %r" % str(out))
    out.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp = tempfile.mkstemp(dir=str(out.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as zf:
                for name in sorted(members):
                    zf.writestr(name, members[name])
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, out)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return out


# ---- verify --------------------------------------------------------------
def verify_package(path: str | os.PathLike) -> dict:
    """Verify manifest, sizes, names, SHA256, and referenced members."""
    p = Path(path)
    if not p.is_file() or p.is_symlink():
        raise PackageError("archive is not a regular file")

    try:
        with open(p, "rb") as f:
            head = f.read(4)
        if head != ZIP_MAGIC:
            raise PackageError("not a ZIP archive")

        with zipfile.ZipFile(p, "r") as zf:
            infos = zf.infolist()
            if len(infos) > MAX_MEMBERS:
                raise PackageError("too many members")

            names = [i.filename for i in infos]
            if len(names) != len(set(names)):
                raise PackageError("duplicate member names")

            for info in infos:
                _safe_member_name(info.filename)
                mode = info.external_attr >> 16
                if mode and stat.S_ISLNK(mode):
                    raise PackageError("symlink entry rejected: %r" % info.filename)

            if "manifest.json" not in names:
                raise PackageError("manifest.json missing")

            manifest_raw = zf.read("manifest.json")
            manifest = json.loads(manifest_raw.decode("utf-8"))
            if not isinstance(manifest, dict):
                raise PackageError("manifest is not a dict")
            if manifest.get("format") != MANIFEST_FORMAT:
                raise PackageError("unknown manifest format")

            declared = manifest.get("members")
            if not isinstance(declared, dict):
                raise PackageError("manifest members missing")

            expected = set(names) - {"manifest.json"}
            if set(declared) != expected:
                raise PackageError("manifest members do not match archive")

            total = 0
            for info in infos:
                if info.filename == "manifest.json":
                    continue
                if info.file_size > MAX_MEMBER_BYTES:
                    raise PackageError("member too large: %r" % info.filename)
                total += info.file_size
                if total > MAX_TOTAL_BYTES:
                    raise PackageError("archive too large")
                data = _read_bounded(zf.open(info), MAX_MEMBER_BYTES)
                entry = declared[info.filename]
                if entry.get("size") != len(data):
                    raise PackageError("size mismatch: %r" % info.filename)
                if entry.get("sha256") != _sha256(data):
                    raise PackageError("hash mismatch: %r" % info.filename)

            # Re-validate show.json.
            try:
                show_doc = json.loads(zf.read("show.json").decode("utf-8"))
            except (KeyError, json.JSONDecodeError) as exc:
                raise PackageError("invalid show.json: %s" % exc)
            doc = validate_show(show_doc)

            # Confirm every referenced clip is present.
            for name in _collect_clip_names(doc):
                member = "media/" + name
                if member not in expected:
                    raise PackageError("referenced clip missing: %r" % name)

            # Uploaded logos and fonts: every referenced one is present and every file is what it claims to be.
            for member, _, ident, _ in _brand_members(doc):
                if member not in expected:
                    raise PackageError("referenced logo or font missing: %r" % ident)
            for member in expected:
                if member.startswith("brand/"):
                    _check_brand_member(member, zf.read(member))

            # Uploaded pictures: the same two checks.
            pictures = set()
            for member in expected:
                if member.startswith("images/"):
                    pictures.add(_check_image_member(member, zf.read(member)))
            for ident in user_images.used_ids(doc):
                if ident not in pictures:
                    raise PackageError("referenced picture missing: %r" % ident)

            # Confirm referenced song is present.
            song_doc = doc.get("song")
            if song_doc:
                sid = song_doc.get("id")
                if not isinstance(sid, str) or not SAFE_SEGMENT_RE.match(sid):
                    raise PackageError("invalid song id: %r" % sid)
                audio_members = [
                    n for n in expected
                    if n.startswith("songs/" + sid + ".") and n != "songs/" + sid + ".json"
                ]
                if not audio_members:
                    raise PackageError("referenced song missing: %r" % sid)

            return manifest
    except zipfile.BadZipFile as exc:
        raise PackageError("bad ZIP archive: %s" % exc)
    except json.JSONDecodeError as exc:
        raise PackageError("invalid JSON in archive: %s" % exc)


def _check_brand_member(member: str, data: bytes) -> None:
    match = re.fullmatch(r"brand/(logos|fonts)/([a-z0-9_]+)(\.json|\.obj)", member)
    if not match or not brand_assets.is_id(match[1], match[2]) or (match[1] == "fonts" and match[3] == ".obj"):
        raise PackageError("unexpected member: %r" % member)
    try:
        brand_assets.check_member(match[1], match[3], data)
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        raise PackageError("invalid logo or font %r: %s" % (member, exc))


def _check_image_member(member: str, data: bytes) -> str:
    match = re.fullmatch(r"images/(upload_[a-z0-9_]+)(\.png|\.jpg)", member)
    if not match or not user_images.is_id(match[1]):
        raise PackageError("unexpected member: %r" % member)
    try:
        user_images.check_member(match[2], data)
    except (ValueError, user_images.Unavailable) as exc:
        raise PackageError("invalid picture %r: %s" % (member, exc))
    return match[1]


# ---- restore -------------------------------------------------------------
def _target_for(name: str, dest: Path) -> Path:
    if name == "show.json" or name == "setup_notes.txt":
        return dest / name
    if name.startswith("media/"):
        return dest / "media" / name[len("media/"):]
    if name.startswith("songs/"):
        return dest / "songs" / name[len("songs/"):]
    if name.startswith(("brand/", "images/")):     # verify_package has matched the exact shape
        return dest.joinpath(*name.split("/"))
    raise PackageError("unexpected member: %r" % name)


def restore_package(path: str | os.PathLike, dest: str | os.PathLike) -> dict:
    """Restore members one-by-one via validated paths. No extractall."""
    manifest = verify_package(path)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest.resolve()

    with zipfile.ZipFile(path, "r") as zf:
        infos = zf.infolist()

        # Preflight: compute targets and check for conflicts.
        targets: list[tuple[str, Path]] = []
        for info in infos:
            if info.filename == "manifest.json":
                continue
            name = _safe_member_name(info.filename)
            target = _target_for(name, dest)
            try:
                target.resolve().relative_to(dest_resolved)
            except ValueError:
                raise PackageError("path escapes destination: %r" % name)
            if target.exists() or target.is_symlink():
                raise PackageError("destination conflict: %r" % name)
            targets.append((name, target))

        created: list[Path] = []
        restored: list[str] = []
        try:
            for name, target in targets:
                info = zf.getinfo(name)
                data = _read_bounded(zf.open(info), MAX_MEMBER_BYTES)
                entry = manifest["members"][name]
                if entry["sha256"] != _sha256(data):
                    raise PackageError("hash mismatch on restore: %r" % name)
                _atomic_write(target, data)
                created.append(target)
                restored.append(name)
        except Exception:
            for t in created:
                try:
                    t.unlink()
                except OSError:
                    pass
            raise

    return {"restored": restored, "manifest": manifest}


# ---- limitations ---------------------------------------------------------
LIMITATIONS = (
    "restore_package only materializes files; it does not apply show state to a "
    "live KuboShow instance. Callers must load show.json via KuboShow's project/load "
    "API and re-register clips/songs through ClipLibrary/SongLibrary. Song sidecar "
    "metadata is copied verbatim and re-read by SongLibrary on load. Members are "
    "read fully into memory, bounded by MAX_MEMBER_BYTES and MAX_TOTAL_BYTES."
)

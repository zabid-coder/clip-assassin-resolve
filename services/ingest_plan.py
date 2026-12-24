"""Read-only, deterministic studio footage grouping and smart asset routing."""
import hashlib
import json
import re
from pathlib import Path

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".m4v", ".avi", ".braw", ".arri", ".mxf", ".r3d"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".aac", ".m4a", ".flac", ".aiff"}
STILL_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".exr", ".dng"}
SUPPORTED_EXTENSIONS = VIDEO_EXTENSIONS | AUDIO_EXTENSIONS | STILL_EXTENSIONS

IGNORED_FOLDERS = {
    "davinci resolve database",
    "davinci database",
    "database",
    "after effects",
    "fcpx",
    "illustrator",
    "photoshop",
    "premiere",
    "export",
    "exports",
    "production documents",
    "documents",
    "__macosx",
    "cacheclip",
    "client approvals & exports",
    "motion graphics",
}

RAW_NAMES = {
    "raw footages",
    "raw footage",
    "footage",
    "raw",
    "01_raw",
    "01_raw_footage",
    "01_raw footages",
    "02_footage",
    "camera",
    "production",
}

BG_MUSIC_NAMES = {"bg music", "music", "audio & music", "03_audio", "audio"}
VOICEOVER_NAMES = {"voiceover", "voice over", "vo", "audio & voiceover", "narration"}
SFX_NAMES = {"sfx", "sound", "sound effects", "sound fx"}
LOGO_NAMES = {"logo", "logos", "logos & branding", "graphics", "graphics & assets", "04_graphics", "branding"}
AUDIO_NAMES = BG_MUSIC_NAMES | VOICEOVER_NAMES | SFX_NAMES
NESTED_AUDIO_NAMES = {"audio", "sound", "recorder", "zoom", "tascam", "external audio"}

# Camera storage internal directories stay attached to their enclosing card group.
CARD_INTERNALS = {
    "private",
    "avchd",
    "bdmv",
    "stream",
    "m4root",
    "xdroot",
    "dcim",
    "contents",
    "clip",
    "clips",
    "video",
    "avf_info",
}

RESOLVE_CLIP_COLORS = ["Orange", "Teal", "Purple", "Lime", "Blue", "Yellow", "Pink", "Apricot"]


def natural(value):
    return tuple((1, int(p)) if p.isdigit() else (0, p.casefold()) for p in re.split(r"(\d+)", str(value)))


def plan_ingest(folder, separate_stills: bool = False):
    root = Path(folder).expanduser().absolute()
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Choose an existing project footage folder (not a symlink).")

    groups: dict[Path, list[tuple[str, int]]] = {}
    nested_audio_map: dict[Path, list[tuple[str, int]]] = {}
    bg_music_files: list[str] = []
    voiceover_files: list[str] = []
    sfx_files: list[str] = []
    logo_files: list[str] = []
    stills_files: list[str] = []
    asset_bytes = {"bg_music": 0, "voiceover": 0, "sfx": 0, "logos": 0, "stills": 0, "nested_audio": 0}
    seen: set[tuple[int, int]] = set()
    signatures = []

    def children(path: Path):
        return sorted(
            (p for p in path.iterdir() if not p.name.startswith(".") and not p.is_symlink()),
            key=lambda p: natural(p.name),
        )

    def register_file(file: Path) -> int | None:
        if file.suffix.lower() not in SUPPORTED_EXTENSIONS:
            return None
        stat = file.stat()
        identity = (stat.st_dev, stat.st_ino)
        if identity in seen:
            return None
        seen.add(identity)
        signatures.append((file.relative_to(root).as_posix(), stat.st_size, stat.st_mtime_ns))
        return stat.st_size

    def add_footage(file: Path, owner: Path):
        size = register_file(file)
        if size is None:
            return
        if separate_stills and file.suffix.lower() in STILL_EXTENSIONS:
            stills_files.append(str(file))
            asset_bytes["stills"] += size
            return
        groups.setdefault(owner, []).append((str(file), size))

    def add_asset(file: Path, bucket: str):
        size = register_file(file)
        if size is None:
            return
        if bucket == "bg_music":
            bg_music_files.append(str(file))
            asset_bytes["bg_music"] += size
        elif bucket == "voiceover":
            voiceover_files.append(str(file))
            asset_bytes["voiceover"] += size
        elif bucket == "sfx":
            sfx_files.append(str(file))
            asset_bytes["sfx"] += size
        elif bucket == "logos":
            logo_files.append(str(file))
            asset_bytes["logos"] += size

    def add_nested_audio(file: Path, owner: Path):
        size = register_file(file)
        if size is None:
            return
        nested_audio_map.setdefault(owner, []).append((str(file), size))
        asset_bytes["nested_audio"] += size

    def visit_asset(path: Path, bucket: str):
        for item in children(path):
            if item.is_file():
                add_asset(item, bucket)
            elif item.is_dir():
                visit_asset(item, bucket)

    def visit_nested_audio(path: Path, owner: Path):
        for item in children(path):
            if item.is_file():
                add_nested_audio(item, owner)
            elif item.is_dir():
                visit_nested_audio(item, owner)

    def visit_footage(path: Path, owner: Path | None = None):
        entries = children(path)
        for item in entries:
            if item.is_file():
                add_footage(item, owner or path)
        for item in entries:
            if not item.is_dir():
                continue
            name = item.name.casefold()
            if name in IGNORED_FOLDERS:
                continue
            # Separate top-level studio asset folders if scanning root directly (no Raw Footages wrapper)
            if owner is None and path == root and (name in AUDIO_NAMES or name in LOGO_NAMES):
                continue
            # Preserve nested external-recorder Audio folders inside Raw Footages (e.g. Day 01/Audio)
            if owner is None and name in NESTED_AUDIO_NAMES:
                visit_nested_audio(item, item)
                continue
            fixed = owner
            if not fixed and (name in CARD_INTERNALS or name.endswith(".rdc")):
                fixed = path
            visit_footage(item, fixed)

    entries = children(root)
    raw_roots = [p for p in entries if p.is_dir() and p.name.casefold() in RAW_NAMES]
    if raw_roots:
        for path in raw_roots:
            visit_footage(path)
        for path in entries:
            if path.is_file():
                add_footage(path, root)
    else:
        visit_footage(root)

    # Scan top-level categorized studio asset folders
    for path in entries:
        if not path.is_dir():
            continue
        name = path.name.casefold()
        if name in VOICEOVER_NAMES:
            visit_asset(path, "voiceover")
        elif name in SFX_NAMES:
            visit_asset(path, "sfx")
        elif name in BG_MUSIC_NAMES:
            visit_asset(path, "bg_music")
        elif name in LOGO_NAMES:
            visit_asset(path, "logos")

    result = []
    used_names = set()
    for idx, path in enumerate(sorted(groups, key=lambda p: natural(p.relative_to(root)))):
        relative = path.relative_to(root)
        parts = list(relative.parts) or ["Loose Media"]
        if len(raw_roots) == 1 and parts[0].casefold() in RAW_NAMES:
            parts = parts[1:] or ["Loose Media"]
        base = " · ".join(part.replace(" · ", " - ") for part in parts) + " Timeline"
        name, n = base, 2
        while name.casefold() in used_names:
            name = f"{base} ({n})"
            n += 1
        used_names.add(name.casefold())
        file_entries = groups[path]
        files = [f for f, _ in file_entries]
        total_bytes = sum(sz for _, sz in file_entries)
        folder_label = relative.as_posix() if relative.parts else "."
        group_id = hashlib.sha1(folder_label.encode("utf-8")).hexdigest()[:12]
        result.append({
            "id": group_id,
            "folder": folder_label,
            "parts": list(relative.parts),
            "timeline": name,
            "files": files,
            "file_count": len(files),
            "total_bytes": total_bytes,
            "suggested_color": RESOLVE_CLIP_COLORS[idx % len(RESOLVE_CLIP_COLORS)],
        })

    nested_audio = []
    for path in sorted(nested_audio_map, key=lambda p: natural(p.relative_to(root))):
        relative = path.relative_to(root)
        file_entries = nested_audio_map[path]
        nested_audio.append({
            "folder": relative.as_posix(),
            "parts": list(relative.parts),
            "files": [f for f, _ in file_entries],
            "file_count": len(file_entries),
            "total_bytes": sum(sz for _, sz in file_entries),
        })

    all_audio = bg_music_files + voiceover_files + sfx_files
    fingerprint = hashlib.sha256(json.dumps(signatures, sort_keys=True).encode()).hexdigest()
    return {
        "root": str(root),
        "groups": result,
        "audio_files": all_audio,
        "bg_music_files": bg_music_files,
        "voiceover_files": voiceover_files,
        "sfx_files": sfx_files,
        "logo_files": logo_files,
        "stills_files": stills_files,
        "nested_audio": nested_audio,
        "assets": {
            "bg_music": {"count": len(bg_music_files), "bytes": asset_bytes["bg_music"]},
            "voiceover": {"count": len(voiceover_files), "bytes": asset_bytes["voiceover"]},
            "sfx": {"count": len(sfx_files), "bytes": asset_bytes["sfx"]},
            "logos": {"count": len(logo_files), "bytes": asset_bytes["logos"]},
            "stills": {"count": len(stills_files), "bytes": asset_bytes["stills"]},
            "nested_audio": {
                "count": sum(item["file_count"] for item in nested_audio),
                "bytes": asset_bytes["nested_audio"],
            },
        },
        "fingerprint": fingerprint,
        "file_count": sum(g["file_count"] for g in result),
        "audio_count": len(all_audio),
        "total_bytes": sum(g["total_bytes"] for g in result) + sum(asset_bytes.values()),
    }

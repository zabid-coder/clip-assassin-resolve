import os
import sys
import time
import subprocess
import logging
from services.jobs import checkpoint
import re
from datetime import datetime
from typing import List, Dict, Any, Tuple

logger = logging.getLogger("clip_assassin.master_ingest")

from contextlib import nullcontext
from services.ingest_plan import SUPPORTED_EXTENSIONS, IGNORED_FOLDERS, plan_ingest

def get_versioned_project_name(base_name: str, existing_projects: list[str]) -> str:
    has_match = any(p == base_name or p.startswith(f"{base_name}_v") for p in existing_projects)
    if not has_match:
        return base_name
    
    version = 2
    while f"{base_name}_v{version}" in existing_projects or (version == 1 and base_name in existing_projects):
        version += 1
    return f"{base_name}_v{version}"

def ensure_resolve_running(core, lock=None) -> tuple[bool, str]:
    guard = lock if lock is not None else nullcontext()
    with guard:
        success, msg = core.connect()
    if success:
        return True, "Connected to DaVinci Resolve."

    try:
        if sys.platform == "darwin":
            res = subprocess.run(["osascript", "-e", 'tell application "DaVinci Resolve" to activate'], capture_output=True)
            if res.returncode != 0:
                res2 = subprocess.run(["osascript", "-e", 'tell application "DaVinci Resolve Studio" to activate'], capture_output=True)
                if res2.returncode != 0:
                    subprocess.Popen(["open", "-a", "DaVinci Resolve"])
        elif sys.platform == "win32":
            win_paths = [
                r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe",
                os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Blackmagic Design", "DaVinci Resolve", "Resolve.exe"),
            ]
            launched = False
            for p in win_paths:
                if os.path.exists(p):
                    subprocess.Popen([p])
                    launched = True
                    break
            if not launched:
                return False, "DaVinci Resolve executable not found. Open DaVinci Resolve manually and reconnect."
        else:
            subprocess.Popen(["resolve"])
    except Exception as e:
        return False, f"Failed to launch Resolve: {str(e)}"

    # Poll for connection up to 35s without holding native_lock during sleep
    for _ in range(35):
        checkpoint(None, None)
        time.sleep(1)
        with guard:
            success, msg = core.connect()
        if success:
            return True, "Resolve started and connected successfully."

    return False, "Could not connect to DaVinci Resolve. Please ensure DaVinci Resolve is open, and close any open dialogs/modal windows (like 'Add Project Library' or 'Preferences') inside Resolve."

def create_master_folder_structure(parent_dir: str, project_name: str, client_name: str = "", project_type: str = "Standard Video", custom_date: str = "") -> tuple[bool, str, str]:
    """
    Creates a Post Haste-style standardized Master Folder structure on disk.
    Returns (success, message, folder_path).
    """
    if not parent_dir or not os.path.exists(parent_dir):
        return False, f"Invalid parent folder path: '{parent_dir}'", ""
    
    clean_proj = project_name.strip() if project_name else ""
    if not clean_proj:
        return False, "Project name is required", ""
    clean_client = client_name.strip() if client_name else ""
    date_str = custom_date.strip() if custom_date and custom_date.strip() else time.strftime("%Y-%m-%d")
    
    for part in (clean_proj, clean_client, date_str):
        if part in (".", "..") or any(c in part for c in '/\\\0'):
            return False, "Project, client and date must not contain path separators", ""
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return False, "Date must use YYYY-MM-DD", ""
    if clean_client:
        folder_name = f"{date_str}_{clean_client}_{clean_proj}"
    else:
        folder_name = f"{date_str}_{clean_proj}"
        
    master_path = os.path.join(parent_dir, folder_name)
    
    # Preset folder hierarchies (All presets include 'Logos & Branding')
    if "Social" in project_type:
        subfolders = [
            os.path.join("Raw Footages", "Card 01"),
            "Davinci Resolve Database",
            "Logos & Branding",
            "Audio & Music",
            "Graphics & Assets",
            "Exports"
        ]
    elif "Commercial" in project_type:
        subfolders = [
            os.path.join("Raw Footages", "Camera A"),
            os.path.join("Raw Footages", "Camera B"),
            "Davinci Resolve Database",
            "Logos & Branding",
            "Audio & Voiceover",
            "Motion Graphics",
            "Photoshop",
            "Client Approvals & Exports",
            "Documents"
        ]
    else: # Standard Video & Film
        subfolders = [
            os.path.join("Raw Footages", "Card 01"),
            os.path.join("Raw Footages", "Card 02"),
            "Davinci Resolve Database",
            "Logos & Branding",
            "BG Music",
            "After Effects",
            "Photoshop",
            "Exports",
            "Production Documents"
        ]
        
    try:
        os.makedirs(master_path, exist_ok=True)
        for sf in subfolders:
            os.makedirs(os.path.join(master_path, sf), exist_ok=True)
        return True, f"✓ Master Folder structure successfully created at: {master_path}", master_path
    except Exception as e:
        return False, f"Failed to create Master Folder: {str(e)}", ""

def _existing_media_paths(root_folder) -> set[str]:
    """Collect normalized file paths already present in the open Resolve project's Media Pool."""
    paths: set[str] = set()

    def walk(folder):
        if not folder:
            return
        for clip in folder.GetClipList() or []:
            try:
                fp = clip.GetClipProperty("File Path")
                if not fp and hasattr(clip, "GetClipProperty"):
                    props = clip.GetClipProperty()
                    if isinstance(props, dict):
                        fp = props.get("File Path", "")
                if fp:
                    paths.add(os.path.normcase(os.path.abspath(str(fp))))
            except Exception:
                continue
        for sub in folder.GetSubFolderList() or []:
            walk(sub)

    walk(root_folder)
    return paths


def _get_or_create_bin(media_pool, parent, name: str):
    for sub in parent.GetSubFolderList() or []:
        if sub.GetName() == name:
            return sub
    return media_pool.AddSubFolder(parent, name)


def _apply_project_format(project, fps: str, resolution: str) -> None:
    if fps:
        try:
            project.SetSetting("timelineFrameRate", str(fps))
        except Exception:
            pass
    if resolution and "x" in resolution and resolution != "match":
        try:
            w, h = resolution.lower().split("x", 1)
            project.SetSetting("timelineResolutionWidth", str(int(w)))
            project.SetSetting("timelineResolutionHeight", str(int(h)))
        except Exception:
            pass


def _apply_timeline_format(timeline, fps: str, resolution: str) -> None:
    if not timeline:
        return
    if fps or (resolution and "x" in resolution and resolution != "match"):
        try:
            timeline.SetSetting("useCustomSettings", "1")
        except Exception:
            pass
    if fps:
        try:
            timeline.SetSetting("timelineFrameRate", str(fps))
        except Exception:
            pass
    if resolution and "x" in resolution and resolution != "match":
        try:
            w, h = resolution.lower().split("x", 1)
            timeline.SetSetting("timelineResolutionWidth", str(int(w)))
            timeline.SetSetting("timelineResolutionHeight", str(int(h)))
        except Exception:
            pass


def process_master_ingest(
    core,
    master_folder_path: str,
    plan: dict | None = None,
    lock=None,
    options: dict | None = None,
) -> tuple[bool, str]:
    guard = lock if lock is not None else nullcontext()
    opts = options or {}
    target_mode = opts.get("target_mode", "new_project")
    fps = str(opts.get("fps") or "").strip()
    resolution = str(opts.get("resolution") or "match").strip()
    separate_stills = bool(opts.get("separate_stills", False))
    auto_color_clips = bool(opts.get("auto_color_clips", False))
    create_main_edit = bool(opts.get("create_main_edit", False))
    include_assets = {
        "bg_music": True,
        "voiceover": True,
        "sfx": True,
        "logos": True,
        "stills": True,
        "nested_audio": True,
        **(opts.get("include_assets") or {}),
    }
    overrides = {o["id"]: o for o in (opts.get("group_overrides") or []) if isinstance(o, dict) and o.get("id")}

    if not master_folder_path or not os.path.isdir(master_folder_path):
        return False, f"Invalid master folder path: '{master_folder_path}'"

    if plan is None:
        try:
            plan = plan_ingest(master_folder_path, separate_stills=separate_stills)
        except (ValueError, OSError) as exc:
            return False, str(exc)

    active_groups = []
    for group in plan["groups"]:
        ov = overrides.get(group.get("id", ""), {})
        if ov.get("enabled", True) is False:
            continue
        merged = {
            **group,
            "timeline": (ov.get("timeline") or "").strip() or group["timeline"],
            "create_timeline": ov.get("create_timeline", True),
            "color": ov.get("color") or group.get("suggested_color", ""),
        }
        active_groups.append(merged)

    has_any_assets = any(
        (
            include_assets["bg_music"] and plan.get("bg_music_files"),
            include_assets["voiceover"] and plan.get("voiceover_files"),
            include_assets["sfx"] and plan.get("sfx_files"),
            include_assets["logos"] and plan.get("logo_files"),
            include_assets["stills"] and plan.get("stills_files"),
            include_assets["nested_audio"] and plan.get("nested_audio"),
        )
    )
    if not active_groups and not has_any_assets:
        return False, "No supported footage or assets selected. No Resolve changes were made."
    master_folder_path = plan["root"]

    connected, conn_msg = ensure_resolve_running(core, lock=lock)
    if not connected:
        return False, conn_msg

    with guard:
        pm = core.project_manager
        if not pm:
            return False, "Could not access Resolve Project Manager."

        if target_mode == "current_project":
            project = core.project or pm.GetCurrentProject()
            if not project:
                return False, "No Resolve project is currently open. Open a project or switch Target Mode to New Project."
            core.project = project
            target_project_name = project.GetName()
        else:
            base_project_name = os.path.basename(os.path.normpath(master_folder_path))
            existing_projects = pm.GetProjectListInCurrentFolder() or []
            target_project_name = get_versioned_project_name(base_project_name, existing_projects)

            project = pm.CreateProject(target_project_name)
            if not project:
                return False, f"Failed to create/open project: '{target_project_name}'"
            core.project = project
            _apply_project_format(project, fps, resolution)

            try:
                project.SetSetting("projectMediaLocation", master_folder_path)
                cache_dir = os.path.join(master_folder_path, "CacheClip")
                gallery_dir = os.path.join(master_folder_path, ".gallery")
                os.makedirs(cache_dir, exist_ok=True)
                os.makedirs(gallery_dir, exist_ok=True)
                project.SetSetting("perfCacheClipsLocation", cache_dir)
                project.SetSetting("colorGalleryStillsLocation", gallery_dir)
            except Exception as e:
                logger.info(f"Working Folders setting note: {e}")

        core.media_pool = project.GetMediaPool()
        media_pool = core.media_pool
        if not media_pool:
            return False, "Could not access Media Pool in Resolve project."

        root_folder = media_pool.GetRootFolder()
        existing_paths = _existing_media_paths(root_folder) if target_mode == "current_project" else set()
        skipped_duplicates = 0
        created_timelines = []
        imported_total = 0

        projects_bin = _get_or_create_bin(media_pool, root_folder, "Projects")
        bins = {(): root_folder}
        failures = []

        def ensure_nested_bin(parts_tuple):
            parent = root_folder
            for depth in range(1, len(parts_tuple) + 1):
                key = parts_tuple[:depth]
                if key not in bins:
                    bins[key] = _get_or_create_bin(media_pool, parent, parts_tuple[depth - 1])
                parent = bins[key]
                if not parent:
                    return None
            return parent

        def filter_new(files: list[str]) -> list[str]:
            nonlocal skipped_duplicates
            if not existing_paths:
                return files
            fresh = []
            for fp in files:
                norm = os.path.normcase(os.path.abspath(fp))
                if norm in existing_paths:
                    skipped_duplicates += 1
                else:
                    existing_paths.add(norm)
                    fresh.append(fp)
            return fresh

        # 1. Footage Groups -> Mirrored Bins + Optional Timelines + Optional Clip Color
        for group_index, group in enumerate(active_groups):
            checkpoint(
                15 + group_index / max(1, len(active_groups)) * 65,
                f"Importing {group_index + 1}/{len(active_groups)}: {group['folder']}",
            )
            files_to_import = filter_new(group["files"])
            if not files_to_import:
                continue
            parts = tuple(group["parts"]) or ("Loose Media",)
            parent = ensure_nested_bin(parts)
            if not parent:
                return False, f"Could not create bin for {group['folder']}. Partial project retained."
            media_pool.SetCurrentFolder(parent)
            imported_items = media_pool.ImportMedia(files_to_import) or []
            if isinstance(imported_items, dict):
                imported_items = list(imported_items.values())
            imported_total += len(imported_items)
            if len(imported_items) != len(files_to_import):
                failures.append(f"{group['folder']}: imported {len(imported_items)}/{len(files_to_import)} files")
            if auto_color_clips and group.get("color"):
                for clip in imported_items:
                    try:
                        clip.SetClipColor(group["color"])
                    except Exception:
                        pass
            if imported_items and group.get("create_timeline", True):
                if not projects_bin:
                    return False, "Could not create Projects bin. Partial project retained."
                media_pool.SetCurrentFolder(projects_bin)
                tl_name = core.unique_timeline_name(group["timeline"]) if target_mode == "current_project" else group["timeline"]
                timeline = media_pool.CreateTimelineFromClips(tl_name, imported_items)
                if timeline:
                    _apply_timeline_format(timeline, fps, resolution)
                    created_timelines.append(tl_name)
                else:
                    failures.append(f"Could not create {tl_name}")

        # 2. Nested External Recorder Audio inside Raw Footages
        if include_assets["nested_audio"] and plan.get("nested_audio"):
            checkpoint(82, "Importing nested recorder audio")
            for audio_grp in plan["nested_audio"]:
                fresh = filter_new(audio_grp["files"])
                if not fresh:
                    continue
                target_bin = ensure_nested_bin(tuple(audio_grp["parts"]))
                if target_bin:
                    media_pool.SetCurrentFolder(target_bin)
                    imported = media_pool.ImportMedia(fresh) or []
                    imported_total += len(imported)
                else:
                    failures.append(f"Could not create bin for {audio_grp['folder']}")

        # 3. Categorized Studio Asset Bins (BG Music, Voiceover, SFX, Logos, Stills)
        checkpoint(88, "Importing studio asset bins")
        asset_bins = [
            ("bg_music", plan.get("bg_music_files", []), ("Audio", "BG Music")),
            ("voiceover", plan.get("voiceover_files", []), ("Audio", "Voiceover")),
            ("sfx", plan.get("sfx_files", []), ("Audio", "SFX")),
            ("logos", plan.get("logo_files", []), ("Logos & Graphics",)),
            ("stills", plan.get("stills_files", []), ("Stills & Photos",)),
        ]
        # Backward compatibility: if only legacy audio_files was populated in a custom plan
        if (
            not any(plan.get(k) for k in ("bg_music_files", "voiceover_files", "sfx_files"))
            and plan.get("audio_files")
        ):
            asset_bins.append(("bg_music", plan["audio_files"], ("Audio & Music",)))

        for key, files, bin_parts in asset_bins:
            if not include_assets.get(key, True) or not files:
                continue
            fresh = filter_new(files)
            if not fresh:
                continue
            target_bin = ensure_nested_bin(bin_parts)
            if not target_bin:
                failures.append(f"Could not create {' / '.join(bin_parts)} bin")
                continue
            media_pool.SetCurrentFolder(target_bin)
            imported = media_pool.ImportMedia(fresh) or []
            if isinstance(imported, dict):
                imported = list(imported.values())
            imported_total += len(imported)
            if len(imported) != len(fresh):
                failures.append(f"{' / '.join(bin_parts)}: imported {len(imported)}/{len(fresh)} files")

        # 4. Optional Master Edit Timeline
        if create_main_edit and projects_bin:
            checkpoint(95, "Creating 01_MAIN_EDIT timeline")
            media_pool.SetCurrentFolder(projects_bin)
            main_name = core.unique_timeline_name("01_MAIN_EDIT")
            main_tl = media_pool.CreateEmptyTimeline(main_name)
            if main_tl:
                _apply_timeline_format(main_tl, fps, resolution)
                project.SetCurrentTimeline(main_tl)
                created_timelines.append(main_name)
            else:
                failures.append(f"Could not create {main_name}")

        pm.SaveProject()

    if failures:
        return False, f"Project '{target_project_name}' partially completed with {len(created_timelines)} timelines. " + "; ".join(failures)
    if imported_total == 0 and not created_timelines:
        if skipped_duplicates > 0:
            return True, f"All {skipped_duplicates} files were already in '{target_project_name}'. Nothing duplicated."
        return False, f"Project '{target_project_name}' had no supported media imported. Check folders and codecs."
    mode_label = "Updated" if target_mode == "current_project" else "Created"
    dup_note = f" ({skipped_duplicates} duplicates skipped)" if skipped_duplicates else ""
    tl_note = f" · Timelines: {', '.join(created_timelines)}" if created_timelines else ""
    return True, f"✓ {mode_label} '{target_project_name}': imported {imported_total} files{dup_note}{tl_note}"


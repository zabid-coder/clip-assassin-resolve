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

def process_master_ingest(core, master_folder_path: str, plan: dict | None = None, lock=None) -> tuple[bool, str]:
    guard = lock if lock is not None else nullcontext()
    if not master_folder_path or not os.path.isdir(master_folder_path):
        return False, f"Invalid master folder path: '{master_folder_path}'"

    if plan is None:
        try:
            plan = plan_ingest(master_folder_path)
        except (ValueError, OSError) as exc:
            return False, str(exc)
    if not plan["groups"]:
        return False, "No supported footage found. No Resolve project was created."
    master_folder_path = plan["root"]

    connected, conn_msg = ensure_resolve_running(core, lock=lock)
    if not connected:
        return False, conn_msg

    with guard:
        pm = core.project_manager
        if not pm:
            return False, "Could not access Resolve Project Manager."

        base_project_name = os.path.basename(os.path.normpath(master_folder_path))
        existing_projects = pm.GetProjectListInCurrentFolder() or []
        target_project_name = get_versioned_project_name(base_project_name, existing_projects)

        project = pm.CreateProject(target_project_name)
        if not project:
            return False, f"Failed to create/open project: '{target_project_name}'"

        core.project = project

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
            return False, "Could not access Media Pool in new project."

        root_folder = media_pool.GetRootFolder()
        created_timelines = []
        projects_bin = media_pool.AddSubFolder(root_folder, "Projects")

        bins = {(): root_folder}
        failures = []
        for group_index, group in enumerate(plan["groups"]):
            checkpoint(
                15 + group_index / max(1, len(plan["groups"])) * 75,
                f"Importing {group_index + 1}/{len(plan['groups'])}: {group['folder']}",
            )
            parts = tuple(group["parts"]) or ("Loose Media",)
            parent = root_folder
            for depth in range(1, len(parts) + 1):
                key = parts[:depth]
                if key not in bins:
                    bins[key] = media_pool.AddSubFolder(parent, parts[depth - 1])
                parent = bins[key]
                if not parent:
                    return False, f"Could not create bin for {group['folder']}. Partial project retained."
            media_pool.SetCurrentFolder(parent)
            imported_items = media_pool.ImportMedia(group["files"]) or []
            if isinstance(imported_items, dict):
                imported_items = list(imported_items.values())
            if len(imported_items) != len(group["files"]):
                failures.append(f"{group['folder']}: imported {len(imported_items)}/{len(group['files'])} files")
            if imported_items:
                if not projects_bin:
                    return False, "Could not create Projects bin. Partial project retained."
                media_pool.SetCurrentFolder(projects_bin)
                timeline = media_pool.CreateTimelineFromClips(group["timeline"], imported_items)
                if timeline:
                    created_timelines.append(group["timeline"])
                else:
                    failures.append(f"Could not create {group['timeline']}")
        if plan["audio_files"]:
            music_bin = media_pool.AddSubFolder(root_folder, "Audio & Music")
            if not music_bin:
                failures.append("Could not create Audio & Music bin")
            else:
                media_pool.SetCurrentFolder(music_bin)
                imported_audio = media_pool.ImportMedia(plan["audio_files"]) or []
                if len(imported_audio) != len(plan["audio_files"]):
                    failures.append(f"Audio: imported {len(imported_audio)}/{len(plan['audio_files'])} files")

        pm.SaveProject()
    if failures:
        return False, f"Project '{target_project_name}' partially completed with {len(created_timelines)} timelines. " + "; ".join(failures)
    if not created_timelines:
        return False, f"Project '{target_project_name}' was created, but no supported footage was imported. Check media folders and codecs."
    return True, f"✓ Successfully created project '{target_project_name}' with {len(created_timelines)} Card Timelines inside Projects Bin: {', '.join(created_timelines)}"


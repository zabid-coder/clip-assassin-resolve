"""Health, OS browse/open helpers, local settings, and export presets."""
import logging
from pathlib import Path
import platform
import subprocess
import sys
from fastapi import APIRouter
from pydantic import BaseModel

from config import config
import db
from services.path_safety import validate_user_path

logger = logging.getLogger("clip_assassin.system")
router = APIRouter(prefix="/api", tags=["system"])


class SettingRequest(BaseModel):
    key: str
    value: str


class PresetRequest(BaseModel):
    name: str
    data: dict


class StandardResponse(BaseModel):
    success: bool
    message: str


@router.get("/health")
def health():
    return {"success": True, "version": config.APP_VERSION}


@router.get("/browse")
def browse_path(type: str = "file"):
    """Browser-mode fallback file/folder picker (desktop mode uses pywebview native bridge)."""
    try:
        if platform.system() == "Darwin":
            if type == "folder":
                script = 'POSIX path of (choose folder with prompt "Select Folder")'
            elif type == "save":
                script = 'POSIX path of (choose file name with prompt "Save As...")'
            else:
                script = 'POSIX path of (choose file with prompt "Select File")'
            result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
            if result.returncode == 0:
                return {"success": True, "path": result.stdout.strip()}
            return {"success": False, "error": "Cancelled"}

        if platform.system() == "Windows":
            # Run tkinter in a short-lived subprocess on its own main thread (avoids Starlette threadpool deadlock)
            mode = type if type in ("folder", "save", "file") else "file"
            snippet = (
                "import tkinter as tk; from tkinter import filedialog; "
                "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True); "
                + (
                    "p = filedialog.askdirectory(title='Select Folder'); "
                    if mode == "folder"
                    else "p = filedialog.asksaveasfilename(title='Save As...'); "
                    if mode == "save"
                    else "p = filedialog.askopenfilename(title='Select File'); "
                )
                + "r.destroy(); print(p or '')"
            )
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            result = subprocess.run(
                [sys.executable, "-c", snippet],
                capture_output=True,
                text=True,
                creationflags=creationflags,
                timeout=300,
            )
            chosen = result.stdout.strip()
            if result.returncode == 0 and chosen:
                return {"success": True, "path": chosen}
            return {"success": False, "error": "Cancelled"}

        return {"success": False, "error": f"File dialog not supported on {platform.system()}"}
    except Exception as e:
        logger.error("Browse dialog error: %s", e)
        return {"success": False, "error": str(e)}


@router.get("/open_folder")
def open_folder(path: str):
    """Open an existing folder in the OS file manager with path validation."""
    try:
        app_root = Path(__file__).resolve().parents[1]
        safe_dir = validate_user_path(path, kind="dir", base_dir=app_root)
        if platform.system() == "Darwin":
            subprocess.run(["open", str(safe_dir)], check=False)
        elif platform.system() == "Windows":
            subprocess.run(["explorer", str(safe_dir)], check=False)
        else:
            subprocess.run(["xdg-open", str(safe_dir)], check=False)
        return {"success": True}
    except Exception as e:
        logger.error("Open folder error: %s", e)
        return {"success": False, "error": str(e)}


@router.get("/settings")
def get_settings():
    return {"success": True, "settings": db.get_all_settings()}


@router.post("/settings", response_model=StandardResponse)
def save_setting(req: SettingRequest):
    db.set_setting(req.key, req.value)
    return StandardResponse(success=True, message="Setting saved")


@router.get("/presets")
def get_presets():
    return {"success": True, "presets": db.get_all_presets()}


@router.post("/presets", response_model=StandardResponse)
def save_preset(req: PresetRequest):
    db.save_preset(req.name, req.data)
    return StandardResponse(success=True, message="Preset saved")


@router.delete("/presets/{preset_id}", response_model=StandardResponse)
def delete_preset(preset_id: int):
    db.delete_preset(preset_id)
    return StandardResponse(success=True, message="Preset deleted")

"""Bundled and user Resolve template library, streaming asset upload, and font helpers."""
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

import runtime
from services import library
from services.path_safety import validate_user_path

router = APIRouter(prefix="/api", tags=["library"])


class PathInput(BaseModel):
    path: str


class TemplateImportRequest(BaseModel):
    template_name: str


class StandardResponse(BaseModel):
    success: bool
    message: str


@router.get("/assets")
def get_assets():
    return runtime.engine.get_templates()


@router.post("/import_template", response_model=StandardResponse)
def import_resolve_asset(req: TemplateImportRequest):
    success, message = runtime.engine.import_template(req.template_name)
    return StandardResponse(success=success, message=message)


@router.post("/assets/upload")
async def upload_asset(request: Request, filename: str):
    if Path(filename).name != filename or "\\" in filename or filename.startswith("."):
        raise HTTPException(400, "Invalid asset filename")
    if Path(filename).suffix.lower() not in {".drfx", ".setting", ".png", ".jpg", ".jpeg", ".wav", ".mp3", ".mov", ".mp4"}:
        raise HTTPException(400, "Unsupported asset type")
    directory = Path(runtime.engine.asset_directory())
    destination = directory / filename
    temporary = directory / (".upload-" + uuid4().hex)
    if destination.exists():
        raise HTTPException(409, "An asset with that filename already exists")
    size = 0
    try:
        with temporary.open("xb") as handle:
            async for chunk in request.stream():
                size += len(chunk)
                if size > 512 * 1024 * 1024:
                    raise HTTPException(413, "Asset must be 512 MB or smaller")
                handle.write(chunk)
        if not size:
            raise HTTPException(400, "Asset is empty")
        if destination.exists():
            raise HTTPException(409, "An asset with that filename already exists")
        if destination.suffix.lower() == ".drfx":
            library.archive_entries(temporary)
        temporary.rename(destination)
        if destination.suffix.lower() == ".drfx":
            await run_in_threadpool(library.scan_folder, str(directory))
    finally:
        temporary.unlink(missing_ok=True)
    return {"success": True, "message": f"Added {filename} to the library"}


@router.get("/library")
def library_catalog():
    return {"success": True, "packages": library.catalog()}


@router.get("/library/{package_id}/preview")
def package_preview_image(package_id: str):
    package = library.package_by_id(package_id)
    if not package.get("preview"):
        raise HTTPException(404, "No preview image available")
    path = (library.BUNDLED / package["preview"]).resolve()
    if not path.is_relative_to(library.BUNDLED.resolve()) or not path.is_file():
        raise HTTPException(404, "Preview image not found")
    return FileResponse(str(path))


@router.get("/library/{package_id}/notes")
def package_notes(package_id: str):
    package = library.package_by_id(package_id)
    folder = library.package_path(package).parent
    notes = []
    for item in package.get("notes", []):
        path = (folder / item["path"]).resolve()
        if path.is_relative_to(folder.resolve()) and path.is_file():
            notes.append({"name": item["name"], "text": path.read_text(encoding="utf-8", errors="replace")[:20000]})
    return {"success": True, "notes": notes}


@router.get("/library/{package_id}/verify")
def verify_package(package_id: str):
    return {"success": True, "installation": library.install_status(library.package_by_id(package_id), True)}


@router.post("/library/scan")
def scan_library(req: PathInput):
    safe_dir = validate_user_path(req.path, kind="dir")
    return library.scan_folder(str(safe_dir))


@router.post("/library/fonts/refresh")
def refresh_fonts():
    library.font_families.cache_clear()
    return {"success": True, "message": "Font status refreshed", "packages": library.catalog()}


@router.post("/library/fonts/install")
def open_font_file(req: PathInput):
    path = validate_user_path(req.path, kind="file", allowed_exts=(".ttf", ".otf", ".ttc"))
    if sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=True)
    elif sys.platform == "win32":
        os.startfile(str(path))
    else:
        subprocess.run(["xdg-open", str(path)], check=True)
    return {
        "success": True,
        "message": "Font installer opened. Complete installation, restart Resolve, then refresh font status.",
    }

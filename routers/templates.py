"""Folder preset CRUD, preview, generation, capture, and path-safe import/export."""
from typing import Any, Dict, List
from uuid import uuid4
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import db
from models.ingest_template import FolderNode, IngestTemplate, TemplateParameter
from services.builtin_templates import get_builtin_template_by_id, get_builtin_templates
from services.folder_presets import capture
from services.path_safety import validate_user_path
from services.template_engine import template_engine

router = APIRouter(prefix="/api", tags=["templates"])


class StandardResponse(BaseModel):
    success: bool
    message: str


class PathInput(BaseModel):
    path: str


class TemplateImportRequest(BaseModel):
    template_name: str


class TemplateCreateRequest(BaseModel):
    name: str
    description: str
    category: str = "Custom"
    parameters: List[TemplateParameter] = Field(default_factory=list)
    structure: List[FolderNode] = Field(default_factory=list)


class TemplatePreviewRequest(BaseModel):
    template_id: str
    parameters: Dict[str, Any]
    base_path: str = "/preview"


class TemplateGenerateRequest(BaseModel):
    template_id: str
    parameters: Dict[str, Any]
    base_path: str
    dry_run: bool = False


class TemplatePreviewResponse(BaseModel):
    success: bool
    preview_tree: str
    item_count: int


class TemplateGenerateResponse(BaseModel):
    success: bool
    message: str
    created_items: List[Dict[str, Any]]
    total_items: int
    base_path: str


def find_template(template_id: str):
    builtin = get_builtin_template_by_id(template_id)
    if builtin:
        return builtin
    for data in db.get_folder_templates():
        if data["id"] == template_id:
            return IngestTemplate(**data)
    return None


@router.get("/templates")
def get_templates():
    builtin = [t.to_dict() for t in get_builtin_templates()] + db.get_folder_templates()
    return {"success": True, "templates": builtin}


@router.get("/templates/builtin")
def get_builtin_template_list():
    templates = [
        {
            "id": t.id,
            "name": t.name,
            "description": t.description,
            "category": t.category,
            "tags": t.tags,
            "parameters": [p.model_dump() for p in t.parameters],
            "builtin_params": t.builtin_params,
        }
        for t in get_builtin_templates()
    ]
    return {"success": True, "templates": templates}


@router.get("/templates/{template_id}")
def get_template_detail(template_id: str):
    template = find_template(template_id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    return {"success": True, "template": template.to_dict()}


@router.post("/templates/preview", response_model=TemplatePreviewResponse)
def preview_template(req: TemplatePreviewRequest):
    template = find_template(req.template_id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    preview_tree = template_engine.get_preview_tree(template, req.parameters, req.base_path)
    result = template_engine.generate_structure(template, req.parameters, req.base_path, dry_run=True)
    return TemplatePreviewResponse(
        success=result["success"],
        preview_tree=preview_tree,
        item_count=result.get("total_items", 0),
    )


@router.post("/templates/generate", response_model=TemplateGenerateResponse)
def generate_template_structure(req: TemplateGenerateRequest):
    template = find_template(req.template_id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    result = template_engine.generate_structure(template, req.parameters, req.base_path, req.dry_run)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=", ".join(result["errors"]))
    return TemplateGenerateResponse(
        success=True,
        message=f"Successfully created {result['total_items']} items",
        created_items=result.get("created", []) or result.get("preview", []),
        total_items=result["total_items"],
        base_path=result["base_path"],
    )


@router.post("/templates/create")
@router.post("/templates")
def create_custom_template(req: TemplateCreateRequest):
    template = IngestTemplate(id=f"custom-{uuid4().hex[:12]}", **req.model_dump())
    if not template.name.strip() or not template.structure:
        raise HTTPException(400, "Template name and structure are required")
    db.save_folder_template(template)
    return {"success": True, "message": f"Template '{template.name}' saved", "template": template.to_dict()}


@router.put("/templates/{template_id}")
def update_custom_template(template_id: str, req: TemplateCreateRequest):
    if not find_template(template_id):
        raise HTTPException(404, "Template not found")
    if get_builtin_template_by_id(template_id):
        raise HTTPException(400, "Save a copy to customize a built-in template")
    if not req.name.strip() or not req.structure:
        raise HTTPException(400, "Template name and structure are required")
    template = IngestTemplate(id=template_id, **req.model_dump())
    db.save_folder_template(template)
    return {"success": True, "message": "Template updated", "template": template.to_dict()}


@router.delete("/templates/{template_id}", response_model=StandardResponse)
def delete_custom_template(template_id: str):
    if not db.delete_folder_template(template_id):
        raise HTTPException(404, "Custom template not found")
    return StandardResponse(success=True, message="Template deleted")


@router.post("/templates/import", response_model=StandardResponse)
def import_template_file(req: TemplateImportRequest):
    try:
        safe_path = validate_user_path(req.template_name, kind="file", allowed_exts=(".json",))
        template = template_engine.import_template(str(safe_path))
        template.id = f"custom-{uuid4().hex[:12]}"
        db.save_folder_template(template)
        return StandardResponse(success=True, message=f"Template '{template.name}' imported")
    except Exception as exc:
        raise HTTPException(400, str(exc))


@router.post("/templates/export", response_model=StandardResponse)
def export_template_file(template_id: str, filepath: str):
    template = find_template(template_id)
    if not template:
        raise HTTPException(404, "Template not found")
    try:
        safe_path = validate_user_path(filepath, kind="write_file", allowed_exts=(".json",))
        template_engine.export_template(template, str(safe_path))
        return StandardResponse(success=True, message=f"Template exported to {safe_path}")
    except Exception as exc:
        raise HTTPException(400, str(exc))


@router.post("/folder-presets/capture")
def capture_folder_preset(req: PathInput):
    return capture(req.path)

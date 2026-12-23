"""DaVinci Resolve workspace, context, stats, render status, and thin editorial endpoints."""
from typing import List, Literal, Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field

import runtime
from services import workflows

router = APIRouter(prefix="/api", tags=["resolve"])


class ConnectResponse(BaseModel):
    success: bool
    message: str


class StandardResponse(BaseModel):
    success: bool
    message: str


class CutRequest(BaseModel):
    timecodes: str
    reverse: bool = False
    clip_name: Optional[str] = ""


class ClipPickRequest(BaseModel):
    names: str


class MarkerRequest(BaseModel):
    color: str = "All"


class FlagRequest(BaseModel):
    color: str = "Green"


class MergeRequest(BaseModel):
    timeline_names: str


class WatermarkRequest(BaseModel):
    image_path: str
    position: Literal["top-right", "top-left", "bottom-right", "bottom-left", "center"] = "top-right"
    scale: float = Field(default=0.17, ge=0.05, le=1.0)
    opacity: float = Field(default=100.0, ge=5.0, le=100.0)
    margin_pct: float = Field(default=5.0, ge=0.0, le=30.0)


class QuickTitleRequest(BaseModel):
    text: str = Field(default="New Title", min_length=1, max_length=200)
    font_size: Optional[float] = Field(default=None, ge=0.01, le=0.5)
    color: Optional[str] = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")


class AdjustmentLayerRequest(BaseModel):
    track_index: int = Field(default=5, ge=1, le=20)
    duration_seconds: float = Field(default=5.0, ge=0.5, le=600.0)


class BatchRenderRequest(BaseModel):
    timelines: List[str]
    target_dir: str
    preset_name: str


class ThumbnailRequest(BaseModel):
    mode: str
    target_dir: str


class ShotlistRequest(BaseModel):
    format: str
    target_path: str
    template_path: Optional[str] = ""


class MasterIngestRequest(BaseModel):
    master_folder_path: str


class IngestScanRequest(BaseModel):
    master_folder_path: str
    separate_stills: bool = True


class CreateMasterFolderRequest(BaseModel):
    parent_dir: str
    project_name: str
    client_name: Optional[str] = ""
    project_type: Optional[str] = "Standard Video"
    custom_date: Optional[str] = ""


class CreateMasterFolderResponse(BaseModel):
    success: bool
    message: str
    folder_path: str


class SocialReframeRequest(BaseModel):
    format: str = Field(default="9:16", pattern="^(9:16|1:1|4:5)$")


class SetTimelineRequest(BaseModel):
    timeline_name: str


class BadWordsCleanRequest(BaseModel):
    colors: List[str]


class RenameRequest(BaseModel):
    prefix: str
    start_number: int = Field(default=1, ge=1)
    scope: str = Field(default="timeline", pattern="^(timeline|selected)$")


class SilenceRequest(BaseModel):
    threshold_db: int = Field(default=-40, ge=-100, le=0)
    min_silence_ms: int = Field(default=500, ge=1, le=60000)
    padding_ms: int = Field(default=100, ge=0, le=10000)
    timeout_seconds: int = Field(default=600, ge=30, le=3600)


class JLCutRequest(BaseModel):
    cut_type: str = Field(default="j", pattern="^[jl]$")
    overlap_frames: int = Field(default=10, ge=1, le=1000)


@router.get("/workspace")
def get_workspace():
    return runtime.get_workspace_snapshot(non_blocking=True)


@router.get("/status", response_model=ConnectResponse)
def get_status():
    return ConnectResponse(success=bool(runtime.engine.resolve), message=runtime.engine.connection_message)


@router.post("/connect", response_model=ConnectResponse)
def connect_resolve():
    success, msg = runtime.engine.connect()
    runtime.engine.connection_message = msg
    return ConnectResponse(success=success, message=msg)


@router.get("/stats")
def get_stats():
    return runtime.engine.get_timeline_stats()


@router.get("/context")
def get_global_context():
    return runtime.engine.get_global_context()


@router.post("/set_context", response_model=StandardResponse)
def execute_set_context(req: SetTimelineRequest):
    success, msg = runtime.engine.set_active_timeline(req.timeline_name)
    return StandardResponse(success=success, message=msg)


@router.get("/project_stats")
def get_project_stats():
    return runtime.engine.get_project_stats_detail()


@router.get("/render_presets")
def get_render_presets():
    if not runtime.engine.project:
        return {"success": False, "message": "Connect to a project first", "presets": []}
    return {"success": True, "presets": runtime.engine.project.GetRenderPresetList() or []}


@router.get("/render_status")
def get_render_status():
    return runtime.engine.get_render_status()


@router.get("/badwords/scan")
def scan_badwords_markers():
    return runtime.engine.scan_badwords_markers()


@router.get("/capabilities")
def get_capabilities():
    return workflows.capabilities(runtime.engine)


# Direct editorial endpoints (kept thin for API/test compatibility; UI uses /api/jobs/preview -> /api/jobs)
@router.post("/cut", response_model=StandardResponse)
def execute_cut(req: CutRequest):
    success, msg = runtime.engine.cut_video(req.timecodes, req.reverse, req.clip_name)
    return StandardResponse(success=success, message=msg)


@router.post("/pick_clips", response_model=StandardResponse)
def execute_pick_clips(req: ClipPickRequest):
    success, msg = runtime.engine.pick_clips_from_timeline(req.names)
    return StandardResponse(success=success, message=msg)


@router.post("/markers_to_timeline", response_model=StandardResponse)
def execute_markers(req: MarkerRequest):
    success, msg = runtime.engine.markers_to_timeline(req.color)
    return StandardResponse(success=success, message=msg)


@router.post("/filter_by_flag", response_model=StandardResponse)
def execute_flags(req: FlagRequest):
    success, msg = runtime.engine.filter_by_flag(req.color)
    return StandardResponse(success=success, message=msg)


@router.post("/merge_timelines", response_model=StandardResponse)
def execute_merge(req: MergeRequest):
    success, msg = runtime.engine.merge_timelines(req.timeline_names)
    return StandardResponse(success=success, message=msg)


@router.post("/apply_watermark", response_model=StandardResponse)
def execute_watermark(req: WatermarkRequest):
    success, msg = runtime.engine.apply_watermark_track(
        req.image_path, req.position, req.scale, req.opacity, req.margin_pct
    )
    return StandardResponse(success=success, message=msg)


@router.post("/batch_render", response_model=StandardResponse)
def execute_batch_render(req: BatchRenderRequest):
    success, msg = runtime.engine.batch_render(req.timelines, req.preset_name, req.target_dir)
    return StandardResponse(success=success, message=msg)


@router.post("/extract_thumbnails", response_model=StandardResponse)
def execute_thumbnails(req: ThumbnailRequest):
    success, msg = runtime.engine.extract_thumbnails(req.mode, req.target_dir)
    return StandardResponse(success=success, message=msg)


@router.post("/youtube_chapters", response_model=StandardResponse)
def execute_yt_chapters():
    success, msg = runtime.engine.generate_youtube_chapters()
    return StandardResponse(success=success, message=msg)


@router.post("/organize_bins", response_model=StandardResponse)
def execute_organize_bins():
    success, msg = runtime.engine.organize_media_pool()
    return StandardResponse(success=success, message=msg)


@router.post("/auto_sync", response_model=StandardResponse)
def execute_auto_sync():
    success, msg = runtime.engine.auto_sync_audio()
    return StandardResponse(success=success, message=msg)


@router.post("/social_reframe", response_model=StandardResponse)
def execute_social_reframe(req: SocialReframeRequest):
    success, msg = runtime.engine.create_social_timeline(req.format)
    return StandardResponse(success=success, message=msg)


@router.post("/add_title", response_model=StandardResponse)
def execute_add_title(req: Optional[QuickTitleRequest] = None):
    params = req or QuickTitleRequest()
    success, msg = runtime.engine.add_quick_title(params.text, params.font_size, params.color)
    return StandardResponse(success=success, message=msg)


@router.post("/add_adjustment_layer", response_model=StandardResponse)
def execute_add_adjustment(req: Optional[AdjustmentLayerRequest] = None):
    params = req or AdjustmentLayerRequest()
    success, msg = runtime.engine.add_adjustment_layer(params.track_index, params.duration_seconds)
    return StandardResponse(success=success, message=msg)


@router.post("/export_shotlist", response_model=StandardResponse)
def execute_export_shotlist(req: ShotlistRequest):
    success, msg = runtime.engine.export_shotlist_doc(req.format, req.target_path, req.template_path)
    return StandardResponse(success=success, message=msg)


@router.post("/ingest/scan")
def scan_ingest_folder(req: IngestScanRequest):
    from services.ingest_plan import plan_ingest

    plan = plan_ingest(req.master_folder_path, separate_stills=req.separate_stills)
    ws = runtime.get_workspace_snapshot(non_blocking=True, lock_timeout=0.2)
    return {
        "success": True,
        "root": plan["root"],
        "fingerprint": plan["fingerprint"],
        "file_count": plan["file_count"],
        "audio_count": plan["audio_count"],
        "total_bytes": plan["total_bytes"],
        "groups": [
            {
                "id": g["id"],
                "folder": g["folder"],
                "timeline": g["timeline"],
                "file_count": g["file_count"],
                "total_bytes": g["total_bytes"],
                "suggested_color": g["suggested_color"],
            }
            for g in plan["groups"]
        ],
        "assets": plan["assets"],
        "active_project": ws.get("context", {}).get("project", ""),
    }


@router.post("/master_ingest", response_model=StandardResponse)
def execute_master_ingest(req: MasterIngestRequest):
    success, msg = runtime.engine.run_master_ingest(req.master_folder_path)
    return StandardResponse(success=success, message=msg)


@router.post("/create_master_folder", response_model=CreateMasterFolderResponse)
def execute_create_master_folder(req: CreateMasterFolderRequest):
    success, msg, folder_path = runtime.engine.run_create_master_folder(
        req.parent_dir, req.project_name, req.client_name, req.project_type, req.custom_date
    )
    return CreateMasterFolderResponse(success=success, message=msg, folder_path=folder_path)


@router.post("/subtitles", response_model=StandardResponse)
def execute_subtitles():
    success, msg = runtime.engine.generate_subtitles()
    return StandardResponse(success=success, message=msg)


@router.post("/badwords/clean", response_model=StandardResponse)
def clean_badwords_timeline(req: BadWordsCleanRequest):
    success, msg = runtime.engine.clean_badwords_timeline(req.colors)
    return StandardResponse(success=success, message=msg)


@router.post("/snapshot", response_model=StandardResponse)
def create_snapshot():
    success, msg = runtime.engine.create_snapshot()
    return StandardResponse(success=success, message=msg)


@router.post("/batch_rename", response_model=StandardResponse)
def batch_rename(req: RenameRequest):
    success, msg = runtime.engine.batch_rename_clips(req.prefix, req.start_number, req.scope)
    return StandardResponse(success=success, message=msg)


@router.post("/jl_cut", response_model=StandardResponse)
def apply_jl_cuts(req: JLCutRequest):
    success, msg = runtime.engine.apply_jl_cuts(req.cut_type, req.overlap_frames)
    return StandardResponse(success=success, message=msg)


@router.post("/silence_remove", response_model=StandardResponse)
def detect_silence(req: SilenceRequest):
    success, msg = runtime.engine.detect_silence(
        req.threshold_db, req.min_silence_ms, req.padding_ms, req.timeout_seconds
    )
    return StandardResponse(success=success, message=msg)

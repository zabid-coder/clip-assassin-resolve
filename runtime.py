"""Shared runtime singletons and unified non-blocking workspace snapshot."""
import copy
import threading

from resolve_core import ResolveConnection
from services.jobs import JobManager, native_lock
from services import workflows

engine = ResolveConnection()
jobs = JobManager()
job_runner = workflows.runner(engine)

_workspace_cache_lock = threading.Lock()
_last_workspace: dict = {
    "status": {"connected": False, "message": "Not connected"},
    "context": {"project": "", "timelines": [], "current_timeline": ""},
    "stats": {"name": "", "fps": "", "clips": 0, "timecode": ""},
    "render_summary": {"total": 0, "rendering": 0, "queued": 0, "completed": 0, "failed": 0},
}


def get_workspace_snapshot(non_blocking: bool = True, lock_timeout: float = 0.35) -> dict:
    """Return unified Resolve status, context, stats, render summary, and active jobs.

    Uses a bounded lock acquisition so long Resolve operations never hang UI polling.
    """
    acquired = native_lock.acquire(timeout=lock_timeout) if non_blocking else native_lock.acquire()
    if not acquired:
        with _workspace_cache_lock:
            cached = copy.deepcopy(_last_workspace)
        return {
            "success": True,
            "busy": True,
            **cached,
            "active_jobs": jobs.active_count(),
        }

    try:
        engine.refresh()
        connected = bool(engine.resolve)
        status = {"connected": connected, "message": engine.connection_message}

        if engine.project:
            ctx_raw = engine.get_global_context()
            context = (
                {
                    "project": ctx_raw.get("project", ""),
                    "timelines": ctx_raw.get("timelines", []),
                    "current_timeline": ctx_raw.get("current_timeline", ""),
                }
                if ctx_raw.get("success")
                else {"project": "", "timelines": [], "current_timeline": ""}
            )
            stats_raw = engine.get_timeline_stats()
            stats = (
                {
                    "name": stats_raw.get("name", ""),
                    "fps": str(stats_raw.get("fps", "")),
                    "clips": int(stats_raw.get("clips", 0)),
                    "timecode": stats_raw.get("timecode", ""),
                }
                if stats_raw.get("success")
                else {"name": "", "fps": "", "clips": 0, "timecode": ""}
            )
            render_raw = engine.get_render_status()
            render_summary = (
                {
                    "total": int(render_raw.get("total", 0)),
                    "rendering": int(render_raw.get("rendering", 0)),
                    "queued": int(render_raw.get("queued", 0)),
                    "completed": int(render_raw.get("completed", 0)),
                    "failed": int(render_raw.get("failed", 0)),
                }
                if render_raw.get("success")
                else {"total": 0, "rendering": 0, "queued": 0, "completed": 0, "failed": 0}
            )
        else:
            context = {"project": "", "timelines": [], "current_timeline": ""}
            stats = {"name": "", "fps": "", "clips": 0, "timecode": ""}
            render_summary = {"total": 0, "rendering": 0, "queued": 0, "completed": 0, "failed": 0}

        snapshot = {
            "status": status,
            "context": context,
            "stats": stats,
            "render_summary": render_summary,
        }
        with _workspace_cache_lock:
            _last_workspace.update(copy.deepcopy(snapshot))
        return {
            "success": True,
            "busy": False,
            **snapshot,
            "active_jobs": jobs.active_count(),
        }
    finally:
        native_lock.release()

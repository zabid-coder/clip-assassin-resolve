"""Clip Assassin v3.0 FastAPI application factory and SPA host."""
import logging
import os
from pathlib import Path
import sys

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.append(_HERE)

from config import config
import runtime
from services.jobs import native_lock
from routers import integrations, jobs as jobs_router, library, resolve, system, templates

logging.basicConfig(level=getattr(logging, config.LOG_LEVEL.upper(), logging.INFO), format=config.LOG_FORMAT)
logger = logging.getLogger("clip_assassin")

# Re-export shared singletons for direct imports/tests
engine = runtime.engine
jobs = runtime.jobs
job_runner = runtime.job_runner

app = FastAPI(title="Clip Assassin API", version=config.APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_origin_regex=config.CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Direct Resolve endpoints serialize native API calls; /api/workspace manages its own bounded lock.
RESOLVE_PATHS = {
    "status", "connect", "stats", "context", "set_context", "cut", "pick_clips",
    "markers_to_timeline", "filter_by_flag", "merge_timelines", "apply_watermark",
    "batch_render", "extract_thumbnails", "youtube_chapters", "organize_bins", "auto_sync",
    "social_reframe", "add_title", "add_adjustment_layer", "export_shotlist", "master_ingest",
    "subtitles", "import_template", "snapshot", "batch_rename", "project_stats",
    "jl_cut", "render_status", "render_presets", "silence_remove", "badwords/scan", "badwords/clean",
}


@app.middleware("http")
async def resolve_context_middleware(request: Request, call_next):
    route = request.url.path.removeprefix("/api/")
    if route not in RESOLVE_PATHS or request.method == "OPTIONS":
        return await call_next(request)
    await run_in_threadpool(native_lock.acquire)
    try:
        if route not in {"connect", "master_ingest"}:
            await run_in_threadpool(runtime.engine.refresh)
        if route not in {"status", "connect", "master_ingest", "import_template"} and not runtime.engine.project:
            return JSONResponse(content={"success": False, "message": "Open a Resolve project and connect first."})
        return await call_next(request)
    except Exception:
        logger.exception("Resolve operation failed: %s", route)
        return JSONResponse(
            status_code=500,
            content={"success": False, "message": "Resolve operation failed. Reconnect and try again."},
        )
    finally:
        native_lock.release()


@app.exception_handler(ValueError)
async def friendly_value_error(request: Request, exc: ValueError):
    return JSONResponse(status_code=400, content={"success": False, "message": str(exc), "detail": str(exc)})


for router in (
    system.router,
    resolve.router,
    jobs_router.router,
    templates.router,
    library.router,
    integrations.router,
):
    app.include_router(router)

@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
def unknown_api_route(path: str):
    raise HTTPException(404, "API endpoint not found")


# Static React frontend serving
base_dir = sys._MEIPASS if getattr(sys, "frozen", False) else _HERE
frontend_dist = os.path.join(base_dir, "frontend", "dist")

if os.path.isdir(frontend_dist):
    assets_dir = os.path.join(frontend_dist, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{catchall:path}")
    def serve_frontend(catchall: str):
        if catchall.startswith("api/"):
            raise HTTPException(404, "API endpoint not found")
        resolved_dist = Path(frontend_dist).resolve()
        file_path = (resolved_dist / catchall).resolve()
        if not file_path.is_relative_to(resolved_dist):
            raise HTTPException(404, "File not found")
        no_cache = {"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache", "Expires": "0"}
        if file_path.is_file():
            return FileResponse(str(file_path), headers=no_cache)
        return FileResponse(os.path.join(frontend_dist, "index.html"), headers=no_cache)
else:
    logger.warning("Frontend build directory not found at %s. Run 'npm run build' in frontend/.", frontend_dist)


if __name__ == "__main__":
    import uvicorn
    import webbrowser
    from threading import Timer

    if getattr(sys, "frozen", False):
        Timer(1.5, lambda: webbrowser.open(f"http://{config.API_HOST}:{config.API_PORT}")).start()
        uvicorn.run(app, host=config.API_HOST, port=config.API_PORT, reload=False)
    else:
        uvicorn.run("server:app", host=config.API_HOST, port=config.API_PORT, reload=False)

"""Workflow preview, token-verified job queue, and Server-Sent Events (SSE) stream."""
import asyncio
import json
from typing import Any, Dict
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

import runtime
from services import workflows

router = APIRouter(prefix="/api", tags=["jobs"])


class WorkflowInput(BaseModel):
    operation: str
    payload: Dict[str, Any] = Field(default_factory=dict)


class SubmitInput(BaseModel):
    preview_token: str


@router.post("/jobs/preview")
def preview_workflow(req: WorkflowInput):
    return workflows.preview(runtime.engine, req.operation, req.payload)


@router.get("/jobs")
def get_jobs():
    return {"success": True, "jobs": runtime.jobs.list()}


@router.post("/jobs")
def submit_job(req: SubmitInput):
    body = workflows.read_token(req.preview_token)
    current = workflows.preview(runtime.engine, body["operation"], body["payload"])
    if not current["ready"]:
        raise HTTPException(400, "; ".join(current["errors"]))
    if body["source"] != current["source"]:
        raise HTTPException(409, "Resolve selection changed after preview. Review again.")
    return {
        "success": True,
        "job": runtime.jobs.submit(body["operation"], body["payload"], runtime.job_runner, body["source"]),
    }


@router.get("/jobs/{job_id}")
def get_job(job_id: str):
    job = runtime.jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return {"success": True, "job": job}


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    return {"success": True, "job": runtime.jobs.cancel(job_id)}


@router.post("/jobs/{job_id}/retry")
def retry_job(job_id: str):
    previous = runtime.jobs.get(job_id)
    if not previous:
        raise HTTPException(404, "Job not found")
    if previous["status"] in ("queued", "running", "cancelling", "succeeded"):
        raise HTTPException(400, "Only failed, cancelled or interrupted jobs can be retried")
    return workflows.preview(runtime.engine, previous["operation"], previous["payload"])


@router.get("/events")
async def stream_events(request: Request, once: bool = False):
    """Real-time SSE stream pushing job updates and periodic heartbeats."""
    loop = asyncio.get_running_loop()
    queue, unsubscribe = runtime.jobs.subscribe(loop)

    async def event_generator():
        try:
            initial = json.dumps({"jobs": runtime.jobs.list()}, ensure_ascii=False)
            yield f"event: snapshot\ndata: {initial}\n\n"
            if once:
                return
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    payload = json.dumps(event, ensure_ascii=False)
                    yield f"event: {event.get('type', 'job_update')}\ndata: {payload}\n\n"
                except asyncio.TimeoutError:
                    yield "event: heartbeat\ndata: {}\n\n"
        finally:
            unsubscribe()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

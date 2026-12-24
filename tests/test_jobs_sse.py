"""Task 3 tests: SSE job event bus, non-blocking render lock, and unified workspace runtime."""
import asyncio
import threading
import time
from unittest import mock

from services.jobs import JobManager, native_lock
from services import render_jobs


def test_job_manager_sse_subscriber_receives_lifecycle_events(tmp_path):
    manager = JobManager(database=tmp_path / "jobs.db")

    async def scenario():
        loop = asyncio.get_running_loop()
        queue, unsubscribe = manager.subscribe(loop)
        try:
            def runner(op, payload, ctx, source):
                ctx.update(45, "Halfway")
                return {"success": True, "message": "Done"}

            job = manager.submit("snapshot", {}, runner)
            events = []
            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline:
                ev = await asyncio.wait_for(queue.get(), timeout=2.0)
                events.append(ev)
                if ev["job"]["id"] == job["id"] and ev["job"]["status"] == "succeeded":
                    break
            statuses = [e["job"]["status"] for e in events if e["job"]["id"] == job["id"]]
            assert "queued" in statuses
            assert "running" in statuses
            assert "succeeded" in statuses
        finally:
            unsubscribe()

    asyncio.run(scenario())
    manager.pool.shutdown(wait=True)
    assert len(manager._subscribers) == 0


def test_render_jobs_releases_native_lock_during_wait_loop():
    lock = threading.Lock()
    acquired_from_other_thread = threading.Event()
    calls = {"count": 0}

    project = mock.Mock()
    project.IsRenderingInProgress.return_value = False
    project.GetRenderJobList.return_value = [{"JobId": "j1"}]
    project.StartRendering.return_value = True

    def fake_status(jid):
        calls["count"] += 1
        if calls["count"] < 3:
            return {"JobStatus": "Rendering", "CompletionPercentage": calls["count"] * 30}
        return {"JobStatus": "Complete", "CompletionPercentage": 100}

    project.GetRenderJobStatus.side_effect = fake_status

    def probe_lock():
        # Wait until render has started polling, then verify lock can be acquired while waiting
        for _ in range(40):
            if calls["count"] >= 1:
                if lock.acquire(timeout=0.4):
                    acquired_from_other_thread.set()
                    lock.release()
                    return
            time.sleep(0.05)

    t = threading.Thread(target=probe_lock, daemon=True)
    t.start()
    result = render_jobs.render(project, ["j1"], lock=lock, poll_interval=0.15)
    t.join(timeout=2.0)

    assert result["success"] is True
    assert acquired_from_other_thread.is_set(), "native_lock remained blocked during render sleep"


def test_runtime_workspace_snapshot_returns_cached_when_busy():
    import runtime

    runtime._last_workspace.update({
        "status": {"connected": True, "message": "Connected to project: Demo"},
        "context": {"project": "Demo", "timelines": ["Edit 1"], "current_timeline": "Edit 1"},
        "stats": {"name": "Edit 1", "fps": "24", "clips": 5, "timecode": "01:00:00:00"},
        "render_summary": {"total": 0, "rendering": 0, "queued": 0, "completed": 0, "failed": 0},
    })

    acquired = native_lock.acquire(timeout=1.0)
    assert acquired
    try:
        snap = runtime.get_workspace_snapshot(non_blocking=True, lock_timeout=0.05)
        assert snap["success"] is True
        assert snap["busy"] is True
        assert snap["context"]["project"] == "Demo"
    finally:
        native_lock.release()

"""Task 5 tests: modular FastAPI routers, /api/workspace, /api/events SSE, and path safety."""
from pathlib import Path
import sys
from unittest import mock
from urllib.parse import urlencode

from fastapi.testclient import TestClient
import server


def test_health_reports_v3_and_server_is_modular():
    with TestClient(server.app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["version"] == "3.0.0"

    server_lines = len(Path(server.__file__).read_text(encoding="utf-8").splitlines())
    assert server_lines < 200, f"server.py should be slimmed down, got {server_lines} lines"
    assert (Path(server.__file__).parent / "routers" / "jobs.py").is_file()


def test_workspace_unified_endpoint():
    with mock.patch.object(server.engine, "refresh", return_value=False), TestClient(server.app) as client:
        res = client.get("/api/workspace")
        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        assert "status" in body and "context" in body and "stats" in body and "render_summary" in body
        assert "active_jobs" in body


def test_sse_events_endpoint_streams_initial_snapshot():
    with TestClient(server.app) as client:
        with client.stream("GET", "/api/events?once=true") as resp:
            assert resp.status_code == 200
            assert "text/event-stream" in resp.headers["content-type"]
            body = "".join(resp.iter_text())
            assert "event: snapshot" in body


def test_legacy_upload_youtube_removed_and_openai_clear_works(monkeypatch):
    from services import integrations

    monkeypatch.setattr(integrations, "credential", lambda *a, **kw: "")
    with TestClient(server.app) as client:
        assert client.post("/api/upload_youtube").status_code == 404
        res = client.post("/api/integrations/openai/clear")
        assert res.status_code == 200
        assert res.json()["success"] is True


def test_path_safety_enforced_on_export_import_open_folder_and_fonts(tmp_path):
    with TestClient(server.app) as client:
        first_id = client.get("/api/templates").json()["templates"][0]["id"]
        blocked_path = r"C:\Windows\System32\evil.json" if sys.platform == "win32" else "/etc/evil.json"
        # Reject non-.json export and protected system path
        assert client.post("/api/templates/export?" + urlencode({"template_id": first_id, "filepath": blocked_path})).status_code == 400
        assert client.post("/api/templates/export?" + urlencode({"template_id": first_id, "filepath": str(tmp_path / "out.sh")})).status_code == 400

        # Valid export works
        good = tmp_path / "good.json"
        ok = client.post("/api/templates/export?" + urlencode({"template_id": first_id, "filepath": str(good)}))
        assert ok.status_code == 200
        assert good.is_file()

        # Import rejects non-.json
        bad = tmp_path / "bad.txt"
        bad.write_text("hi", encoding="utf-8")
        assert client.post("/api/templates/import", json={"template_name": str(bad)}).status_code == 400

        # open_folder rejects missing folder
        res = client.get(f"/api/open_folder?path={tmp_path / 'does-not-exist'}")
        assert res.status_code == 200
        assert res.json()["success"] is False

        # font install rejects non-font file
        assert client.post("/api/library/fonts/install", json={"path": str(bad)}).status_code == 400

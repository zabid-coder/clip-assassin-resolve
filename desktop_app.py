"""Native desktop shell (pywebview) with persistent storage, dynamic port, and native file dialogs."""
import json
from pathlib import Path
import socket
import sys
import threading
import time
import urllib.request

import uvicorn
import webview

from config import config
import db
from server import app


def find_free_port(preferred: int = 8000, host: str = "127.0.0.1") -> int:
    """Return `preferred` if bindable, otherwise allocate an available ephemeral port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, preferred))
            return preferred
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def get_webview_storage_dir() -> str:
    """Persistent WebView profile directory inside Clip Assassin's app data folder."""
    path = Path(db.data_dir) / "webview"
    path.mkdir(parents=True, exist_ok=True)
    return str(path)


def _dialog_constant(dialog_type: str):
    file_dialog = getattr(webview, "FileDialog", None)
    if dialog_type == "folder":
        return getattr(file_dialog, "FOLDER", getattr(webview, "FOLDER_DIALOG", 20))
    if dialog_type == "save":
        return getattr(file_dialog, "SAVE", getattr(webview, "SAVE_DIALOG", 30))
    return getattr(file_dialog, "OPEN", getattr(webview, "OPEN_DIALOG", 10))


class DesktopBridge:
    """JavaScript API bridge exposed to the frontend as window.pywebview.api."""

    def __init__(self, window_getter):
        self._get_window = window_getter

    def browse(self, dialog_type: str = "file") -> dict:
        window = self._get_window()
        if not window:
            return {"success": False, "error": "Desktop window is not ready"}
        try:
            mode = _dialog_constant(dialog_type)
            result = window.create_file_dialog(mode)
            if not result:
                return {"success": False, "error": "Cancelled"}
            chosen = result[0] if isinstance(result, (list, tuple)) else str(result)
            if not chosen:
                return {"success": False, "error": "Cancelled"}
            return {"success": True, "path": str(chosen)}
        except Exception as exc:
            return {"success": False, "error": str(exc)}


def start_backend_server(host: str, port: int) -> None:
    """Run the FastAPI uvicorn server on localhost."""
    uvicorn.run(app, host=host, port=port, log_level="error")


def wait_for_backend(host: str, port: int, attempts: int = 100) -> dict:
    url = f"http://{host}:{port}/api/health"
    for _ in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                data = json.load(response)
                if data.get("success"):
                    return data
        except (OSError, ValueError):
            time.sleep(0.2)
    raise RuntimeError(f"Clip Assassin backend did not start on {host}:{port}.")


def main() -> None:
    host = config.API_HOST
    port = find_free_port(preferred=config.API_PORT, host=host)

    server_thread = threading.Thread(target=start_backend_server, args=(host, port), daemon=True)
    server_thread.start()

    health = wait_for_backend(host, port)
    if "--smoke-test" in sys.argv:
        print(json.dumps(health))
        return

    window_ref = {"win": None}
    bridge = DesktopBridge(window_getter=lambda: window_ref["win"])

    window_ref["win"] = webview.create_window(
        title=f"Clip Assassin v{config.APP_VERSION}",
        url=f"http://{host}:{port}",
        width=1280,
        height=850,
        min_size=(1024, 700),
        resizable=True,
        background_color="#111318",
        text_select=True,
        js_api=bridge,
    )

    webview.start(private_mode=False, storage_path=get_webview_storage_dir())


if __name__ == "__main__":
    main()

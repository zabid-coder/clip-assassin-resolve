"""Task 6 tests: persistent pywebview storage, dynamic free port, and native file dialog bridge."""
from pathlib import Path
import socket
from unittest import mock

import db


def test_find_free_port_uses_preferred_or_falls_back():
    import desktop_app

    # Bind a temporary ephemeral port to simulate a busy preferred port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        busy_port = s.getsockname()[1]
        picked = desktop_app.find_free_port(preferred=busy_port, host="127.0.0.1")
        assert picked != busy_port
        assert 1024 <= picked <= 65535

    # When preferred port is free, it should return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        free_port = s.getsockname()[1]
    assert desktop_app.find_free_port(preferred=free_port, host="127.0.0.1") == free_port


def test_webview_storage_dir_persists_inside_app_data():
    import desktop_app

    storage = Path(desktop_app.get_webview_storage_dir())
    assert storage.is_dir()
    assert storage.resolve().is_relative_to(Path(db.data_dir).resolve())


def test_desktop_bridge_native_file_dialogs():
    import desktop_app

    win = mock.Mock()
    win.create_file_dialog.side_effect = [
        ("/Users/test/Projects",),
        ["/Users/test/logo.png"],
        "/Users/test/out.csv",
        None,
    ]
    bridge = desktop_app.DesktopBridge(window_getter=lambda: win)

    assert bridge.browse("folder") == {"success": True, "path": "/Users/test/Projects"}
    assert bridge.browse("file") == {"success": True, "path": "/Users/test/logo.png"}
    assert bridge.browse("save") == {"success": True, "path": "/Users/test/out.csv"}
    cancelled = bridge.browse("file")
    assert cancelled["success"] is False


def test_desktop_app_disables_private_mode_and_uses_v3_version():
    source = Path("desktop_app.py").read_text(encoding="utf-8")
    assert "private_mode=False" in source
    assert "storage_path=" in source
    assert "config.APP_VERSION" in source

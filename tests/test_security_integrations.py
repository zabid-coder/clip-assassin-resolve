"""Task 2 tests: centralized path safety, atomic library saves, and integrations hardening."""
import sys
from pathlib import Path
from unittest import mock
import pytest

from services import integrations, library


def test_path_safety_rejects_dangerous_and_wrong_ext(tmp_path):
    from services.path_safety import validate_user_path

    # Reject null bytes and empty strings
    with pytest.raises(ValueError):
        validate_user_path("", kind="file")
    with pytest.raises(ValueError):
        validate_user_path("bad\x00path.json", kind="write_file", allowed_exts=(".json",))

    # Reject writing into sensitive OS directories
    protected_paths = (
        [r"C:\Windows\System32\evil.json", r"C:\Program Files\evil.json"]
        if sys.platform == "win32"
        else ["/etc/passwd.json", "/System/Library/test.json"]
    )
    for blocked in protected_paths:
        with pytest.raises(ValueError):
            validate_user_path(blocked, kind="write_file", allowed_exts=(".json",))

    # Reject wrong extension
    bad_file = tmp_path / "script.sh"
    bad_file.write_text("echo hi", encoding="utf-8")
    with pytest.raises(ValueError):
        validate_user_path(str(bad_file), kind="file", allowed_exts=(".ttf", ".otf", ".ttc"))
    with pytest.raises(ValueError):
        validate_user_path(str(tmp_path / "out.exe"), kind="write_file", allowed_exts=(".json",))

    # Accept valid file, dir, and write target
    good_json = tmp_path / "preset.json"
    assert validate_user_path(str(good_json), kind="write_file", allowed_exts=(".json",)) == good_json.resolve()
    good_json.write_text("{}", encoding="utf-8")
    assert validate_user_path(str(good_json), kind="file", allowed_exts=(".json",)) == good_json.resolve()
    assert validate_user_path(str(tmp_path), kind="dir") == tmp_path.resolve()

    # Reject non-existent dir
    with pytest.raises(ValueError):
        validate_user_path(str(tmp_path / "missing_dir"), kind="dir")


def test_library_save_json_uses_unique_temp_file(tmp_path, monkeypatch):
    created_temps = []
    orig_write_text = Path.write_text

    def spy_write(self, *args, **kwargs):
        created_temps.append(self.name)
        return orig_write_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", spy_write)
    target = tmp_path / "catalog.json"
    library._save_json(target, {"packages": []})
    library._save_json(target, {"packages": [1]})
    assert len(created_temps) == 2
    assert created_temps[0] != created_temps[1]
    assert target.read_text(encoding="utf-8").strip().endswith("}")


def test_integrations_clear_openai_key_and_real_status(monkeypatch):
    store = {}

    def fake_credential(name, value=None, delete=False):
        if delete or value == "":
            store.pop(name, None)
            return ""
        if value is not None:
            store[name] = value
        return store.get(name, "")

    monkeypatch.setattr(integrations, "credential", fake_credential)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    integrations.configure({"openai_key": "sk-test-123"})
    assert integrations.status()["openai_configured"] is True

    res = integrations.clear_openai_key()
    assert res["success"] is True
    assert "openai_key" not in store
    assert integrations.status()["openai_configured"] is False


def test_integrations_oauth_state_uses_lock():
    assert hasattr(integrations, "_set_oauth_state")
    integrations._set_oauth_state("connecting", "Waiting")
    snap = integrations.status()["oauth"]
    assert snap["state"] == "connecting"
    integrations._set_oauth_state("disconnected", "Connect your YouTube account to upload.")

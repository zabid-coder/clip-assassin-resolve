"""Task 1 tests: single version source, dead code cleanup, and SQLite WAL hardening."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3

from config import config
import db

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_single_version_is_3_0_0():
    assert getattr(config, "APP_VERSION", None) == "3.0.0"


def test_sqlite_wal_and_tables_initialized():
    with db.connect() as conn:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0].lower()
        timeout = conn.execute("PRAGMA busy_timeout").fetchone()[0]
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    assert mode == "wal"
    assert timeout >= 5000
    assert {"settings", "export_presets", "folder_templates", "jobs"}.issubset(tables)


def test_sqlite_concurrent_reads_and_writes():
    def worker(idx: int) -> str:
        key = f"concurrent_key_{idx % 5}"
        val = f"val_{idx}"
        db.set_setting(key, val)
        return db.get_setting(key)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(worker, range(40)))
    assert all(r.startswith("val_") for r in results)


def test_dead_modules_and_zero_byte_stubs_removed():
    removed = [
        "task_queue.py",
        "ai_integration.py",
        "plugin_system.py",
        "exceptions.py",
        "logger.py",
        "modules/template_engine.py",
        "templates/Social_Lower_Thirds.drfx",
        "templates/Subscribe_Animation.drfx",
    ]
    still_present = [rel for rel in removed if (REPO_ROOT / rel).exists()]
    assert still_present == [], f"Dead artifacts still exist: {still_present}"

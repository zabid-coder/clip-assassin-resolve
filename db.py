"""Local SQLite persistence with WAL mode and busy-timeout hardening."""
from contextlib import contextmanager
import json
import os
import platform
import sqlite3


def get_app_data_dir() -> str:
    app_name = "ClipAssassin"
    if platform.system() == "Windows":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
        return os.path.join(base, app_name)
    if platform.system() == "Darwin":
        return os.path.join(os.path.expanduser("~"), "Library", "Application Support", app_name)
    return os.path.join(os.path.expanduser("~"), f".{app_name.lower()}")


data_dir = (
    os.path.dirname(os.path.abspath(os.environ["CLIP_ASSASSIN_DB_PATH"]))
    if os.environ.get("CLIP_ASSASSIN_DB_PATH")
    else get_app_data_dir()
)
os.makedirs(data_dir, exist_ok=True)

DB_PATH = os.environ.get("CLIP_ASSASSIN_DB_PATH", os.path.join(data_dir, "settings.db"))


def get_db_connection(db_path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or DB_PATH, timeout=5.0)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


@contextmanager
def connect(db_path: str | None = None):
    conn = get_db_connection(db_path)
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | None = None) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS export_presets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                data TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS folder_templates (
                id TEXT PRIMARY KEY,
                data TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                data TEXT NOT NULL
            )
            """
        )


def get_setting(key: str, default: str = "") -> str:
    with connect() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row[0] if row else default


def set_setting(key: str, value: str) -> None:
    with connect() as conn:
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))


def get_all_settings() -> dict[str, str]:
    with connect() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        return {row[0]: row[1] for row in rows}


def get_all_presets() -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT id, name, data FROM export_presets ORDER BY id").fetchall()
        return [{"id": row[0], "name": row[1], "data": json.loads(row[2])} for row in rows]


def save_preset(name: str, data_dict: dict) -> None:
    data_str = json.dumps(data_dict)
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO export_presets (name, data) VALUES (?, ?)",
            (name, data_str),
        )


def delete_preset(preset_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM export_presets WHERE id = ?", (preset_id,))


# Folder templates use the validated IngestTemplate schema, separate from render presets.
def save_folder_template(template) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO folder_templates (id, data) VALUES (?, ?)",
            (template.id, template.to_json()),
        )


def get_folder_templates() -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT data FROM folder_templates ORDER BY id").fetchall()
        return [json.loads(row[0]) for row in rows]


def delete_folder_template(template_id: str) -> bool:
    with connect() as conn:
        return conn.execute("DELETE FROM folder_templates WHERE id = ?", (template_id,)).rowcount > 0


# Initialize database on module load
init_db()

# -*- mode: python ; coding: utf-8 -*-
"""Single source-of-truth PyInstaller spec for Clip Assassin v3.0.0 (macOS & Windows)."""
import sys
from PyInstaller.utils.hooks import collect_all

if SPECPATH not in sys.path:
    sys.path.insert(0, SPECPATH)

from config import APP_VERSION

datas = [
    ("frontend/dist", "frontend/dist"),
    ("presets", "presets"),
    ("templates", "templates"),
]
binaries = []
hiddenimports = [
    "config",
    "db",
    "runtime",
    "resolve_core",
    "time_parser",
    "server",
    "routers.resolve",
    "routers.jobs",
    "routers.templates",
    "routers.library",
    "routers.integrations",
    "routers.system",
    "models.ingest_template",
    "modules.master_ingest",
    "modules.audio_tools",
    "modules.export_tools",
    "modules.magic_tools",
    "modules.timeline_tools",
    "modules.utility_tools",
    "modules.badwords_tools",
    "modules.ranges",
    "services.builtin_templates",
    "services.folder_presets",
    "services.ingest_plan",
    "services.integrations",
    "services.jobs",
    "services.library",
    "services.path_safety",
    "services.render_jobs",
    "services.template_engine",
    "services.workflows",
]

for pkg in ("webview", "keyring", "uvicorn", "fastapi"):
    tmp_ret = collect_all(pkg)
    datas += tmp_ret[0]
    binaries += tmp_ret[1]
    hiddenimports += tmp_ret[2]

icon_file = "app_icon.icns" if sys.platform == "darwin" else "icon.ico" if sys.platform == "win32" else "app_icon.png"

a = Analysis(
    ["desktop_app.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Clip Assassin",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_file,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Clip Assassin",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Clip Assassin.app",
        icon="app_icon.icns",
        bundle_identifier="com.zabidstudio.clipassassin",
        info_plist={
            "CFBundleShortVersionString": APP_VERSION,
            "CFBundleVersion": APP_VERSION,
            "NSHighResolutionCapable": True,
        },
    )

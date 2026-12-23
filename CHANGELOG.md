# Changelog

Notable changes to Clip Assassin are recorded here. This file follows the Keep a Changelog format; versions use Semantic Versioning.

## [3.0.0] - 2026-12-23

### Added

- **Modular FastAPI Architecture:** Split `server.py` into `runtime.py` and six dedicated routers (`routers/resolve.py`, `routers/jobs.py`, `routers/templates.py`, `routers/library.py`, `routers/integrations.py`, `routers/system.py`).
- **Real-Time SSE & Unified Workspace Snapshot:** Added `GET /api/events` (Server-Sent Events) for live job lifecycle updates and `GET /api/workspace` to replace redundant multi-endpoint polling.
- **Pro Editorial Controls:**
  - Customizable Watermark Track (`position`, `scale`, `opacity`, `margin_pct`) with track-creation safety checks and batch appending.
  - Real Quick Title (`text`, `font_size`, `color`) applying StyledText/Size/RGB directly to Fusion `TextPlus` nodes.
  - Customizable Adjustment Layer (`track_index`, `duration_seconds`) with safe FPS/timecode guards.
  - Exposed `4:5` Social Reframe (`1080×1350`) and full Batch Rename controls (`start_number`, `scope`).
  - Full 16 DaVinci Resolve marker colors in BadWords Cleaner.
  - Configurable Silence Remover export timeout (`30–3600s`).
- **Live Timeline HUD & Deliver Render Queue Monitor:** Added live Timecode, FPS, and Clip Count HUD in the header and wired Resolve's Deliver Render Queue (`/api/render_status`) directly into Export.
- **Master Ingest Pro (11-Folder Studio Default & Interactive Auto Ingest):**
  - Added `Studio Master Production (Default)` (`studio-master-v1`) as the #1 built-in preset matching the 11-folder studio layout (`After Effects`, `BG Music`, `Davinci Resolve Database`, `Export`, `FCPX`, `Illustrator`, `Logo`, `Photoshop`, `Production Documents`, `Raw Footages`, `Voiceover`) with flexible `Cards` / `Multi-Camera` / `Days + Cameras` layouts, comma-separated camera names, optional `SFX` and `Export/Drafts & Final`, clean optional `{client}` naming, and live debounced preview.
  - Added Interactive Auto Ingest Planner (`POST /api/ingest/scan`) with per-group toggles, editable timeline names, Timeline vs Bin-Only switching, camera clip colors, smart studio asset routing (`BG Music`, `Voiceover`, `SFX`, `Logos & Graphics`, `Stills & Photos`, nested recorder `Audio`), New Project vs Incremental Current-Project ingest with duplicate path skipping, FPS/Resolution presets, and optional `01_MAIN_EDIT` timeline creation.
- **Native Desktop Bridge:** Added `window.pywebview.api.browse` native file dialogs, persistent WebView storage (`private_mode=False`), dynamic localhost port allocation, and `--smoke-test` binary verification mode.
- **Frontend Test Suite & Multi-OS CI:** Added Vitest + Testing Library tests (8 tests) and expanded backend tests (71 tests) running across Ubuntu, macOS, and Windows in CI.

### Fixed

- Fixed desktop `localStorage` wipe on exit (`private_mode=True`).
- Fixed Windows `tk.Tk()` off-main-thread file dialog deadlock and macOS `osascript` focus stealing.
- Fixed UI freeze during long renders, silence detection, and ingest by releasing `native_lock` across sleep/analysis intervals.
- Fixed mixed-FPS J/L cut frame-rate conversion bug and `SetSetting` string coercion.
- Fixed dead `Cmd/Ctrl+Shift+S` keyboard shortcut, Command Palette deep-linking to exact sub-tools, `0 dB` silence threshold parsing, `info` toast dot color, and added confirmation to Factory Reset.
- Added centralized cross-platform path validation (`services/path_safety.py`), atomic JSON writes in `services/library.py`, OpenAI API key clearing (`POST /api/integrations/openai/clear`), and SQLite WAL mode with `busy_timeout`.
- Unified macOS/Windows packaging around `Clip Assassin.spec` and fixed broken Inno Setup / cross-platform build script issues.

### Removed

- Removed ~1,200+ lines of unused legacy modules (`task_queue.py`, `ai_integration.py`, `plugin_system.py`, `exceptions.py`, `logger.py`, `modules/template_engine.py`, legacy `upload_to_youtube` stub, and two zero-byte root `.drfx` stubs).

## [2.1.1] - 2026-10-15

### Changed

- Rebuilt the in-app User Manual as a searchable, task-based field guide with a consistent review-first workflow.
- Added step-by-step guidance for Resolve setup, every tool group, folder presets, nested camera/day/card ingest, bundled and custom templates, optional integrations, job recovery and troubleshooting.
- Reworked manual navigation and guide details into compact responsive sections that match the app's dark premium interface.
- Corrected the root ignore rules so Python dependency manifests are included in repository checkouts.

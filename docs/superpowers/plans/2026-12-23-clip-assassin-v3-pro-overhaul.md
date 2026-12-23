# Clip Assassin v3.0 — Pro Studio Overhaul Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade `clip-assassin-resolve` to v3.0.0 with modular FastAPI routers, non-blocking Resolve lock discipline, real-time SSE updates, Pro Editorial Controls, persistent `pywebview` desktop storage + native file dialogs, controlled React UI with Live Header HUD & Deliver Render Queue monitor, expanded backend + frontend tests, and unified macOS/Windows packaging.

**Architecture:** Split the `server.py` monolith into `runtime.py` + six focused `routers/*.py` modules backed by WAL-enabled SQLite (`db.py`) and an event-broadcasting `JobManager` (`services/jobs.py`). Release `native_lock` across sleep/wait/CPU intervals so `/api/workspace` and `/api/events` (SSE) never freeze during long renders or silence detection. Upgrade Resolve editorial modules with full validation and customization, wire a `pywebview` JS dialog bridge with persistent storage and dynamic port binding, and modernize the React frontend with controlled state, deep-linked Command Palette navigation, and Vitest tests.

**Tech Stack:** Python 3.12–3.14, FastAPI, Pydantic v2, Uvicorn, SQLite (WAL), PyWebView, PyInstaller, React 19, TypeScript 6, Vite 6, Tailwind CSS 4, Vitest, Testing Library, Pytest.

## Global Constraints

- Version string across all manifests, UI, installer, and config is `3.0.0` (`config.APP_VERSION = "3.0.0"`).
- All 40 existing backend tests in `tests/` must continue passing alongside new tests (target: 80+ backend tests + frontend Vitest suite).
- Cross-platform support for both macOS and Windows (native desktop via `pywebview` + browser fallback via `launch.py`).
- No dead modules (`task_queue.py`, `ai_integration.py`, `plugin_system.py`, `exceptions.py`, `logger.py`, `modules/template_engine.py`, 0-byte `.drfx` stubs) remain in the repo or packaging specs.
- Resolve live QA verification runs strictly against an isolated QA project, restoring the user's active Resolve project afterward.

---

### Task 1: Foundation — Single Version (`3.0.0`), Dead Code Removal & SQLite WAL Hardening

**Files:**
- Modify: `config.py`
- Modify: `db.py`
- Modify: `tests/conftest.py`
- Delete: `task_queue.py`, `ai_integration.py`, `plugin_system.py`, `exceptions.py`, `logger.py`, `modules/template_engine.py`, `templates/Social_Lower_Thirds.drfx`, `templates/Subscribe_Animation.drfx`
- Test: `tests/test_db_foundation.py`

**Interfaces:**
- Produces:
  - `config.APP_VERSION: str = "3.0.0"`
  - `db.connect(db_path: str | None = None) -> ContextManager[sqlite3.Connection]` (enables `WAL`, `busy_timeout=5000`, `synchronous=NORMAL`, auto-commits/closes)
  - `db.init_db(db_path: str | None = None) -> None` (creates `settings`, `export_presets`, `folder_templates`, `jobs`)

- [ ] **Step 1: Write failing tests in `tests/test_db_foundation.py`**
  Test `config.APP_VERSION == "3.0.0"`, `db.connect()` sets `journal_mode=wal` and `busy_timeout>=5000`, `db.init_db()` creates all 4 tables (`settings`, `export_presets`, `folder_templates`, `jobs`), concurrent read/write threads against `db.set_setting` / `db.get_setting` succeed without `OperationalError`, and dead modules/0-byte stubs are absent from repo root.
- [ ] **Step 2: Run `python3 -m pytest tests/test_db_foundation.py -v` and verify RED**
- [ ] **Step 3: Implement `config.py` (`APP_VERSION = "3.0.0"`), rewrite `db.py` with `contextlib.contextmanager` `connect()` + WAL + single-pass `init_db()`, fix `tests/conftest.py` to clean up its temp dir with `atexit`, and remove the 8 dead files (plus remove unused `template_db` import from `modules/master_ingest.py`)**
- [ ] **Step 4: Run `python3 -m pytest -q tests` and verify all tests pass**
- [ ] **Step 5: Commit (`chore: unify v3.0.0 version, remove dead modules, harden SQLite with WAL`)**

---

### Task 2: Security & Concurrency — Path Safety, Atomic Library Writes & Integrations Hardening

**Files:**
- Create: `services/path_safety.py`
- Modify: `services/library.py`
- Modify: `services/integrations.py`
- Test: `tests/test_security_integrations.py`

**Interfaces:**
- Produces:
  - `services.path_safety.validate_user_path(raw: str, *, kind: Literal["file", "dir", "write_file"], allowed_exts: tuple[str, ...] = ()) -> Path`
  - `services.integrations.clear_openai_key() -> dict`
  - `services.integrations.status() -> dict` (checks real keyring/env presence, thread-safe `_oauth` read)

- [ ] **Step 1: Write failing tests in `tests/test_security_integrations.py`**
  Test `validate_user_path` rejects null bytes, system dirs (`/etc`, `/System`, `/usr`), wrong extensions (e.g. `.exe` for `.json` export or `.sh` for font install), and non-existent dirs for `open_folder`; test `library._save_json` uses unique temp names and concurrent `scan_folder` holds `_lock`; test `integrations.clear_openai_key()` clears saved key and resets `openai_configured` to `False`; test `_oauth` reads/writes use `_oauth_lock`.
- [ ] **Step 2: Run `python3 -m pytest tests/test_security_integrations.py -v` and verify RED**
- [ ] **Step 3: Implement `services/path_safety.py`, fix `services/library.py` (`uuid4` temp file + `_lock` in `scan_folder`), and fix `services/integrations.py` (`clear_openai_key()`, `_oauth_lock` around all `_oauth` accesses, real keyring check in `status()`)**
- [ ] **Step 4: Run `python3 -m pytest -q tests` and verify GREEN**
- [ ] **Step 5: Commit (`fix(security): add path_safety validation, atomic library writes, and safe key clearing`)**

---

### Task 3: Non-Blocking Concurrency, SSE Job Event Bus & Runtime State

**Files:**
- Create: `runtime.py`
- Modify: `services/jobs.py`
- Modify: `services/render_jobs.py`
- Test: `tests/test_jobs_sse.py`

**Interfaces:**
- Produces:
  - `JobManager.subscribe(loop) -> tuple[asyncio.Queue, Callable[[], None]]`
  - `JobManager.snapshot_light(limit=100) -> list[dict]` (avoids full JSON roundtrip per poll)
  - `services.render_jobs.render(project, job_ids, lock=None)` (acquires `lock` per Resolve API call, releases during `time.sleep(0.5)`)
  - `runtime.engine`, `runtime.jobs`, `runtime.job_runner`, `runtime.get_workspace_snapshot(non_blocking=True) -> dict`

- [ ] **Step 1: Write failing tests in `tests/test_jobs_sse.py`**
  Test `JobManager.subscribe` receives `job_update` events when a job is submitted, updated via `checkpoint()`, and finishes; test unsubscribe cleans up cleanly; test `render_jobs.render(..., lock=native_lock)` releases `native_lock` during wait loop so another thread can acquire `native_lock` while a render is in progress; test `runtime.get_workspace_snapshot(non_blocking=True)` returns cached snapshot with `busy=True` when `native_lock` is held.
- [ ] **Step 2: Run `python3 -m pytest tests/test_jobs_sse.py -v` and verify RED**
- [ ] **Step 3: Implement SSE pub/sub + WAL persistence in `services/jobs.py`, non-blocking lock release in `services/render_jobs.py`, and shared state + cached workspace snapshot in `runtime.py`**
- [ ] **Step 4: Run `python3 -m pytest -q tests` and verify GREEN**
- [ ] **Step 5: Commit (`feat(jobs): add SSE event bus, non-blocking render lock, and unified workspace runtime`)**

---

### Task 4: Pro Editorial Controls & DaVinci Resolve Engine Bug Fixes

**Files:**
- Modify: `modules/timeline_tools.py`
- Modify: `modules/magic_tools.py`
- Modify: `modules/audio_tools.py`
- Modify: `modules/ranges.py`
- Modify: `modules/utility_tools.py`
- Modify: `modules/master_ingest.py`
- Modify: `resolve_core.py`
- Modify: `services/workflows.py`
- Test: `tests/test_resolve_pro_tools.py`

**Interfaces:**
- Produces:
  - `timeline_tools.apply_watermark_track(core, image_path, position='top-right', scale=0.17, opacity=100.0, margin_pct=5.0)`
  - `magic_tools.add_quick_title(core, text='New Title', font_size=None, color=None)`
  - `magic_tools.add_adjustment_layer(core, track_index=5, duration_seconds=5.0)`
  - `audio_tools.apply_jl_cuts(core, cut_type='j', overlap_frames=10)` (mixed-FPS safe)
  - `audio_tools.detect_silence(core, threshold_db=-40, min_silence_ms=500, padding_ms=100, timeout_seconds=600)` (non-blocking lock release + guarded `finally`)
  - `master_ingest.process_master_ingest(core, master_folder_path, plan=None)` (single-pass plan reuse + safe Windows launch)
  - Updated Pydantic models & preview/runner wiring in `services/workflows.py` (including `batch_rename` timeline/selected preview check)

- [ ] **Step 1: Write failing tests in `tests/test_resolve_pro_tools.py`**
  Using realistic mock Resolve objects, test:
  1. `apply_watermark_track`: passes `[image_path]`, aborts if `AddTrack` returns `False`, batches appends, sets `ZoomX`/`ZoomY`/`Pan`/`Tilt`/`Opacity` accurately for `top-left`, `bottom-right`, `center`, and reports error if `SetProperty` fails.
  2. `add_quick_title`: sets `StyledText`, `Size`, and RGB (`Red1`/`Green1`/`Blue1`) on `TextPlus` Fusion tool; handles missing Fusion comp gracefully.
  3. `add_adjustment_layer`: custom `track_index` & `duration_seconds`, safe fallback when FPS missing, safe error when timecode unparseable.
  4. `apply_jl_cuts`: 60fps source clip on 24fps timeline passes retime check and computes scaled source handles accurately.
  5. `detect_silence`: respects custom `timeout_seconds`, releases `native_lock` during sleep/analysis, and does not mask primary exception if `finally` cleanup raises.
  6. `ranges.assemble_ranges` & `timeline_tools.merge_timelines`: coerce `SetSetting` values to `str`.
  7. `organize_media_pool`: handles `GetClipProperty("Type") == None` without crashing; `get_project_stats` excludes Timeline/Compound clips from `total_pool_clips`.
  8. `workflows.preview`: requires active timeline for `batch_rename` when `scope='timeline'`, validates new `Watermark`/`QuickTitle`/`AdjustmentLayer`/`Silence` fields, and `runner` passes pre-computed ingest plan.
- [ ] **Step 2: Run `python3 -m pytest tests/test_resolve_pro_tools.py -v` and verify RED**
- [ ] **Step 3: Implement all Resolve module fixes, remove dead legacy blocks in `master_ingest.py`, `resolve_core.py`, `export_tools.py`, and update `services/workflows.py`**
- [ ] **Step 4: Run `python3 -m pytest -q tests` and verify GREEN**
- [ ] **Step 5: Commit (`feat(resolve): add Pro Editorial Controls and fix Resolve API & mixed-FPS bugs`)**

---

### Task 5: FastAPI Router Modularization (`server.py` → `routers/*`)

**Files:**
- Create: `routers/__init__.py`
- Create: `routers/resolve.py`
- Create: `routers/jobs.py`
- Create: `routers/templates.py`
- Create: `routers/library.py`
- Create: `routers/integrations.py`
- Create: `routers/system.py`
- Modify: `server.py`
- Test: `tests/test_routers_api.py`

**Interfaces:**
- Produces:
  - Clean `server.py` (<150 LOC) mounting all 6 routers
  - `GET /api/workspace`, `GET /api/events` (SSE), `POST /api/integrations/openai/clear`
  - Path-safe `/api/templates/import`, `/api/templates/export`, `/api/open_folder`, `/api/library/fonts/install`
  - Safe Windows subprocess `/api/browse` fallback
  - Zero duplicate routes across OpenAPI schema

- [ ] **Step 1: Write failing tests in `tests/test_routers_api.py`**
  Test `GET /api/health` returns `version == "3.0.0"`, `GET /api/workspace` returns unified payload, `GET /api/events` streams SSE `event: snapshot`, `POST /api/integrations/openai/clear` returns success, `POST /api/templates/export` rejects non-`.json` or `/etc` paths with 400, `GET /api/open_folder` rejects non-directory/system paths, and `POST /api/upload_youtube` is removed (404).
- [ ] **Step 2: Run `python3 -m pytest tests/test_routers_api.py -v` and verify RED**
- [ ] **Step 3: Create `routers/*.py` and slim down `server.py` to mount all routers cleanly while preserving compatibility for existing tests**
- [ ] **Step 4: Run `python3 -m pytest -q tests` and verify all tests pass**
- [ ] **Step 5: Commit (`refactor(api): split server.py into modular FastAPI routers with SSE and path safety`)**

---

### Task 6: Desktop App Hardening (`desktop_app.py` & `launch.py`)

**Files:**
- Modify: `desktop_app.py`
- Modify: `launch.py`
- Test: `tests/test_desktop_app.py`

**Interfaces:**
- Produces:
  - `desktop_app.find_free_port(preferred: int = 8000, host: str = "127.0.0.1") -> int`
  - `desktop_app.get_webview_storage_dir() -> str`
  - `desktop_app.DesktopBridge` with `browse(dialog_type: str) -> dict` calling `window.create_file_dialog(...)`
  - `desktop_app.main()` launching uvicorn on dynamic port + `webview.start(private_mode=False, storage_path=...)`

- [ ] **Step 1: Write failing tests in `tests/test_desktop_app.py`**
  Test `find_free_port` returns `preferred` when available and picks a different free port when `preferred` is occupied by a bound socket; test `get_webview_storage_dir()` creates and returns a path inside `db.data_dir`; test `DesktopBridge.browse('folder')` / `('file')` / `('save')` invokes `window.create_file_dialog` and handles cancellation (`None`/empty tuple) cleanly; test `desktop_app` uses `config.APP_VERSION` (`3.0.0`) and `private_mode=False`.
- [ ] **Step 2: Run `python3 -m pytest tests/test_desktop_app.py -v` and verify RED**
- [ ] **Step 3: Implement hardened `desktop_app.py` and update `launch.py` to use `config.APP_VERSION` and dynamic free port**
- [ ] **Step 4: Run `python3 -m pytest -q tests` and verify GREEN**
- [ ] **Step 5: Commit (`fix(desktop): persist pywebview storage, add native file dialog bridge and dynamic port`)**

---

### Task 7: Frontend Core — SSE Real-Time State, Controlled Inputs, Live Header HUD & Navigation Fixes

**Files:**
- Create: `frontend/src/hooks/usePersistedState.ts`
- Modify: `frontend/src/api.ts`
- Modify: `frontend/src/types/api.ts`
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/components/layout/Header.tsx`
- Modify: `frontend/src/components/layout/Sidebar.tsx`
- Modify: `frontend/src/components/workflow/ToolWorkspace.tsx`
- Modify: `frontend/src/components/ui/InputField.tsx`
- Modify: `frontend/src/components/ui/ActionButton.tsx`
- Modify: `frontend/src/pages/DashboardPage.tsx`
- Modify: `frontend/src/pages/SettingsPage.tsx`
- Modify: `frontend/src/styles/glass.css`

**Interfaces:**
- Produces:
  - `api.ts`: `browsePath(type)` (uses `window.pywebview?.api?.browse` with `/api/browse` fallback), `WorkspaceSnapshot` & `RenderQueueStatus` types
  - `usePersistedState<T>(key, initialValue)` hook
  - `ToolWorkspace` accepting optional `requestedTool?: string | null` + `onToolChange?: (id: string) => void` for Command Palette deep-linking
  - `Header` rendering live Timecode / FPS / Clips HUD + busy indicator
  - `App.tsx` using single `/api/workspace` fetch + `EventSource('/api/events')` SSE stream, fixed `Cmd/Ctrl+Shift+S`, aligned `Cmd/Ctrl+1..9`, fixed `info` toast dot (`bg-sky-500`) + dismiss button + hover pause, and clean `DashboardPage` without hidden page mounting

- [ ] **Step 1: Install frontend deps (`npm --prefix frontend ci`) and add `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/jest-dom`; move `lucide-react` from `devDependencies` to `dependencies` and bump `frontend/package.json` to `3.0.0`**
- [ ] **Step 2: Write failing frontend tests in `frontend/src/__tests__/core-ui.test.tsx`**
  Test `Header` renders live Timecode, FPS, and Clip Count; test `InputField` calls `onChange` when `browsePath` resolves; test `SettingsPage` Factory Reset requires confirmation before clearing `localStorage`; test `ToolWorkspace` activates `requestedTool` when deep-linked.
- [ ] **Step 3: Run `npm --prefix frontend run test` and verify RED**
- [ ] **Step 4: Implement Task 7 frontend core files (`usePersistedState`, `api.ts`, `types/api.ts`, `App.tsx`, `Header.tsx`, `Sidebar.tsx`, `ToolWorkspace.tsx`, `InputField.tsx`, `ActionButton.tsx`, `DashboardPage.tsx`, `SettingsPage.tsx`, `glass.css`)**
- [ ] **Step 5: Run `npm --prefix frontend run test && npm --prefix frontend run build && npm --prefix frontend run lint` and verify GREEN**
- [ ] **Step 6: Commit (`feat(ui): add SSE state, live timeline HUD, deep-linked command palette, and controlled inputs`)**

---

### Task 8: Frontend Pro Editorial Controls, Live Render Queue Monitor & Formatted Pages

**Files:**
- Modify: `frontend/src/pages/MagicToolsPage.tsx`
- Modify: `frontend/src/pages/ProcessPage.tsx`
- Modify: `frontend/src/pages/ExportPage.tsx`
- Modify: `frontend/src/pages/CutToolsPage.tsx`
- Modify: `frontend/src/pages/ConnectionsPage.tsx`
- Modify: `frontend/src/pages/JobsPage.tsx`
- Modify: `frontend/src/pages/MasterIngestPage.tsx`
- Modify: `frontend/src/pages/TemplatesPage.tsx`
- Modify: `frontend/src/pages/ManualPage.tsx`
- Modify: `frontend/src/components/workflow/ReviewDialog.tsx`
- Modify: `frontend/src/components/workflow/FolderPresetBuilder.tsx`
- Test: `frontend/src/__tests__/pro-editorial.test.tsx`

**Interfaces:**
- Produces:
  - `ProcessPage`: Controlled Watermark form (position preset, scale, opacity, margin) + Silence Remover with proper `0 dB` parsing and configurable `timeout_seconds`
  - `MagicToolsPage`: Controlled Quick Title (`text`, `font_size`, `color`), Adjustment Layer (`track_index`, `duration_seconds`), `4:5` Reframe button, Batch Rename (`prefix`, `start_number`, `scope`), and all 16 Resolve marker colors in BadWords
  - `ExportPage` & `JobsPage`: Live **Deliver Render Queue Monitor** wired to `/api/render_status` with progress bars & Refresh/Render controls
  - `ConnectionsPage`: OpenAI "Remove key" action wired to `POST /api/integrations/openai/clear`
  - Zero `document.getElementById` calls remaining anywhere in `frontend/src/pages/`

- [ ] **Step 1: Write failing tests in `frontend/src/__tests__/pro-editorial.test.tsx`**
  Test `ProcessPage` submits `threshold_db: 0` when `"0"` entered and sends custom Watermark `position`/`scale`/`opacity`/`margin_pct`; test `MagicToolsPage` renders all 16 Resolve marker colors, `4:5` Reframe button, Quick Title text input, Adjustment Layer track/duration inputs, and Batch Rename `start_number` & `scope`; test `ExportPage` renders live Deliver Render Queue status jobs returned by `/api/render_status`.
- [ ] **Step 2: Run `npm --prefix frontend run test` and verify RED**
- [ ] **Step 3: Implement all Task 8 page upgrades, remove every `document.getElementById`, and format compressed JSX files cleanly**
- [ ] **Step 4: Run `npm --prefix frontend run test && npm --prefix frontend run build && npm --prefix frontend run lint` and verify GREEN**
- [ ] **Step 5: Commit (`feat(ui): add Pro Editorial Controls, Deliver Render Queue monitor, and remove DOM scraping`)**

---

### Task 9: Unified Packaging, CI Matrix, Docs & Live DaVinci Resolve Studio Verification

**Files:**
- Modify: `Clip Assassin.spec`
- Modify: `build_cross_platform.py`
- Modify: `clip_assassin_installer.iss`
- Modify: `requirements.txt`
- Modify: `requirements-dev.txt`
- Modify: `.github/workflows/build.yml`
- Modify: `CHANGELOG.md`
- Modify: `README.md`

**Interfaces:**
- Produces:
  - Single source-of-truth `Clip Assassin.spec` supporting macOS `.app` (`BUNDLE`) and Windows `.exe` (`COLLECT`) with all `routers.*`, `services.*`, `modules.*`, `models.*` hidden imports
  - Fixed `build_cross_platform.py` and `clip_assassin_installer.iss` (`3.0.0`, fixed persistent AppId GUID)
  - Multi-OS CI (`ubuntu-latest`, `macos-latest`, `windows-latest`) running `pytest`, `vitest`, `oxlint`, `tsc/vite build`, plus packaged binary `/api/health` smoke test

- [ ] **Step 1: Update `Clip Assassin.spec`, `build_cross_platform.py`, `clip_assassin_installer.iss`, `requirements.txt`, `requirements-dev.txt`, `.github/workflows/build.yml`, `CHANGELOG.md`, and `README.md`**
- [ ] **Step 2: Run full verification suite: `python3 -m pytest -v tests`, `npm --prefix frontend run test`, `npm --prefix frontend run lint`, `npm --prefix frontend run build`, and Python syntax/compile checks across all `.py` files**
- [ ] **Step 3: Check DaVinci Resolve Studio on this Mac (`get_resolve_status` / backend live test) and execute real QA project verification of upgraded v3.0 workflows (restoring original project afterward)**
- [ ] **Step 4: Commit (`chore(release): unify v3.0.0 packaging, multi-OS CI, and release docs`)**

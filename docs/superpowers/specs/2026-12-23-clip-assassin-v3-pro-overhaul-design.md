# Clip Assassin v3.0 — Pro Studio Overhaul Design Spec

**Date:** 2026-12-23
**Repository:** `zabid-coder/clip-assassin-resolve`
**Target Version:** `3.0.0`
**Target Platforms:** macOS & Windows native desktop app (`pywebview`) + local browser fallback (`launch.py`), tested against DaVinci Resolve Studio 21.1+

---

## 1. Goals & Scope

Upgrade Clip Assassin from `v2.1.1` to a production-hardened, maintainable `v3.0.0` desktop companion for DaVinci Resolve editors:

1. Eliminate all Critical and High bugs uncovered during the codebase audit (storage loss on quit, Windows file dialog deadlock, `native_lock` UI freeze, Resolve frame-math & API bugs, security path-validation gaps, frontend dead shortcuts/DOM scraping, and broken build/installer scripts).
2. Decompose monolithic files (`server.py`, `App.tsx`) into focused, testable modules and remove ~1,200+ LOC of dead orphan code.
3. Replace redundant multi-endpoint polling with a unified `/api/workspace` snapshot, non-blocking lock discipline, and real-time Server-Sent Events (`/api/events`).
4. Deliver **Pro Editorial Controls** (customizable Watermark, real Quick Title, customizable Adjustment Layer, `4:5` Reframe, Batch Rename start number & scope, all 16 Resolve marker colors), a **Live Timeline HUD** in the header, and a **Live Render Queue Monitor** wired to Resolve Deliver.
5. Unify macOS/Windows packaging around a single verified PyInstaller spec, multi-OS CI with linting and binary smoke tests, expanded backend (`pytest`) + frontend (`vitest`) test suites, and live DaVinci Resolve Studio QA verification.

**Explicit Non-Goals (YAGNI):**
- No Electron/Tauri shell rewrite (retain and harden `pywebview` + FastAPI + React).
- No multi-step Workflow Recipe builder or Delivery Pre-Flight Audit subsystem in v3.0 (deferred to future releases).
- No cloud SaaS account system or bundled credentials.

---

## 2. Backend Modularization & Dead Code Cleanup

### 2.1 FastAPI Router Split

Replace the 819-line `server.py` monolith with a thin application shell + six focused `APIRouter` modules under `routers/`:

| Module | Responsibility | Routes |
|---|---|---|
| `server.py` | FastAPI app factory, CORS, unified exception handlers, middleware, SPA static mount, router registration | `/` (SPA), mounts all routers |
| `routers/resolve.py` | DaVinci Resolve status, unified workspace snapshot, context switching, render queue status/presets, BadWords scan, project stats, capabilities, and thin backward-compatible legacy direct routes | `/api/workspace`, `/api/status`, `/api/connect`, `/api/stats`, `/api/context`, `/api/set_context`, `/api/render_status`, `/api/render_presets`, `/api/badwords/scan`, `/api/project_stats`, `/api/capabilities` (+ legacy `/api/cut`, etc. kept thin for API compatibility) |
| `routers/jobs.py` | Preview, token-verified job submission, listing, detail, cancel, retry, and real-time SSE stream | `/api/jobs/preview`, `/api/jobs`, `/api/jobs/{job_id}`, `/api/jobs/{job_id}/cancel`, `/api/jobs/{job_id}/retry`, `/api/events` |
| `routers/templates.py` | Folder preset CRUD, preview, generate, import, export, directory capture | `/api/templates`, `/api/templates/builtin`, `/api/templates/{id}`, `/api/templates/preview`, `/api/templates/generate`, `/api/templates/import`, `/api/templates/export`, `/api/folder-presets/capture` |
| `routers/library.py` | Bundled & user `.drfx` catalog, streaming upload, folder scan, verification, preview/notes, font refresh & install | `/api/library`, `/api/library/{id}/preview`, `/api/library/{id}/notes`, `/api/library/{id}/verify`, `/api/library/scan`, `/api/library/fonts/refresh`, `/api/library/fonts/install`, `/api/assets`, `/api/assets/upload`, `/api/import_template` |
| `routers/integrations.py` | Whisper/OpenAI/YouTube status, configuration, key removal, OAuth connect/disconnect | `/api/integrations`, `/api/integrations/openai/clear`, `/api/integrations/youtube/connect`, `/api/integrations/youtube/disconnect` |
| `routers/system.py` | Health, native/fallback file browse, open folder, settings, export presets | `/api/health`, `/api/browse`, `/api/open_folder`, `/api/settings`, `/api/presets`, `/api/presets/{id}` |

Shared backend runtime state (`engine`, `jobs`, `job_runner`) lives in a small `runtime.py` module imported by routers so routers never circular-import `server.py`.

### 2.2 Dead Code & Stale Asset Removal

Remove the following verified unused/broken artifacts:
- `task_queue.py`, `ai_integration.py`, `plugin_system.py`, `exceptions.py`, `logger.py` (never imported anywhere; broken references inside).
- `modules/template_engine.py` (duplicate legacy `IngestTemplateDB`; superseded by `services/template_engine.py` + `db.py`'s `folder_templates` table).
- Legacy `template_db` functions and unused `create_folder_structure` block in `modules/master_ingest.py` (lines 249–492).
- Legacy contradicting stub `ResolveConnection.upload_to_youtube()` in `resolve_core.py` and `POST /api/upload_youtube` in `server.py` (replaced by `services/integrations.py`'s real OAuth + resumable upload workflow).
- Unused helpers in `resolve_core.py` (`parse_clip_numbers`, `is_resolve_process_running`, `is_fuscript_running`) and `modules/export_tools.py` (`export_csv_data`).
- Zero-byte corrupted root `.drfx` stubs: `templates/Social_Lower_Thirds.drfx` and `templates/Subscribe_Animation.drfx`.

### 2.3 Single Version Source

Define `APP_VERSION = "3.0.0"` in `config.py` and reference it in `server.py`, `desktop_app.py`, `launch.py`, and `build_cross_platform.py`. Update `frontend/package.json`, `Sidebar.tsx`, `SettingsPage.tsx`, `ManualPage.tsx`, and `clip_assassin_installer.iss` to `3.0.0`.

### 2.4 SQLite Concurrency Hardening (`db.py` & `services/jobs.py`)

- Replace raw `sqlite3.connect(DB_PATH)` calls with a context-managed `db.connect()` helper that sets:
  - `timeout=5.0`
  - `PRAGMA journal_mode=WAL`
  - `PRAGMA busy_timeout=5000`
  - `PRAGMA synchronous=NORMAL`
  - Guaranteed `conn.close()` in `finally`.
- Move `folder_templates` and `jobs` table creation into `db.init_db()` so tables are initialized once on startup rather than running `CREATE TABLE IF NOT EXISTS` on every query.
- Ensure `tests/conftest.py` cleans up its temporary DB directory via `tmp_path` / teardown instead of leaking `tempfile.mkdtemp()` folders.

---

## 3. Non-Blocking Concurrency, Unified Workspace & SSE

### 3.1 Fine-Grained `native_lock` Discipline

Currently `workflows.runner` holds `native_lock` across the entire runtime of `start_render` (up to 3600s), `silence_remove` (up to 120s+ WAV export + pydub analysis), and `master_ingest` (up to 35s Resolve launch), freezing every Resolve HTTP request.

**Fix:**
- Introduce `native_lock` acquisition helpers so Resolve IPC calls are serialized **per native API burst**, NOT across sleep/wait/CPU loops:
  - `services/render_jobs.py`: acquire `native_lock` briefly to check/start/poll/stop Resolve render status; release `native_lock` during the `time.sleep(0.5)` wait interval.
  - `modules/audio_tools.py` (`detect_silence`): release `native_lock` during render-progress sleep intervals and during `pydub` CPU silence analysis; re-acquire only for Resolve API calls (`GetRenderJobStatus`, `assemble_ranges`, `finally` cleanup).
  - `modules/master_ingest.py` (`ensure_resolve_running`): release `native_lock` while sleeping between Resolve startup retries; re-acquire only for `core.connect()` and actual import/timeline creation calls.
- Short-circuit `resolve_context_middleware`: `/api/workspace` uses a non-blocking lock attempt (`native_lock.acquire(timeout=0.35)`). If a native burst is momentarily running, `/api/workspace` returns the last cached Resolve snapshot with `busy: true` instead of hanging the browser UI.

### 3.2 Unified `/api/workspace` Endpoint

`GET /api/workspace` returns all top-bar and context state in a single request (one `engine.refresh()` instead of three):

```json
{
  "success": true,
  "busy": false,
  "status": { "connected": true, "message": "Connected to project: Demo" },
  "context": { "project": "Demo", "timelines": ["Edit 01"], "current_timeline": "Edit 01" },
  "stats": { "name": "Edit 01", "fps": "24", "clips": 18, "timecode": "01:00:12:04" },
  "render_summary": { "total": 2, "rendering": 1, "queued": 1, "completed": 0, "failed": 0 },
  "active_jobs": 1
}
```

Legacy `/api/status`, `/api/stats`, and `/api/context` remain functional for backward compatibility, while the frontend switches exclusively to `/api/workspace` + `/api/events`.

### 3.3 Real-Time SSE Stream (`/api/events`)

- `JobManager` maintains a thread-safe subscriber list of `asyncio.Queue` instances (bridged safely via `loop.call_soon_threadsafe`).
- On every job `submit`, `update` (progress/log), status transition, or `cancel`, `JobManager` broadcasts a lightweight JSON event (`{"type": "job_update", "job": ...}`), replacing `App.tsx`'s 1.5-second polling loop and eliminating O(100) full-list `json.loads(json.dumps(...))` deep copies.
- `GET /api/events` streams SSE frames (`event: snapshot`, `event: job_update`, `event: heartbeat` every 15s).
- Frontend connects via `EventSource(`${API}/events`)`, receives an initial `snapshot` of recent jobs, updates individual jobs in-place on `job_update`, and falls back to 5-second `/api/jobs` polling only if SSE disconnects.

---

## 4. Pro Editorial Controls & DaVinci Resolve Engine Fixes

### 4.1 Customizable Watermark (`modules/timeline_tools.py` + `ProcessPage.tsx`)

- **Payload schema (`Watermark`):**
  - `image_path: str`
  - `position: Literal["top-right", "top-left", "bottom-right", "bottom-left", "center"] = "top-right"`
  - `scale: float = Field(default=0.17, ge=0.05, le=1.0)`
  - `opacity: float = Field(default=100.0, ge=5.0, le=100.0)`
  - `margin_pct: float = Field(default=5.0, ge=0.0, le=30.0)`
- **Engine fixes:**
  - Pass `[image_path]` (list, not bare string) to `media_storage.AddItemListToMediaPool`.
  - Check `timeline.AddTrack("video")` return value and abort if track creation fails (prevents overwriting user's top existing video track).
  - Query imported still clip duration once, build all append descriptors in a batch list (or bounded chunks) rather than appending 720 single clips in a loop, then compound into `"Watermark Overlay"`.
  - Compute `Pan` / `Tilt` dynamically from timeline resolution, `position`, `scale`, and `margin_pct`; apply `ZoomX`, `ZoomY`, `Pan`, `Tilt`, `Opacity`; report explicit warning/error if Resolve rejects transform properties instead of `except Exception: pass`.

### 4.2 Real Quick Title (`modules/magic_tools.py` + `MagicToolsPage.tsx`)

- **Payload schema (`QuickTitle`):**
  - `text: str = Field(default="New Title", min_length=1, max_length=200)`
  - `font_size: Optional[float] = Field(default=None, ge=0.01, le=0.5)`
  - `color: Optional[str] = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")`
- **Engine fixes:**
  - Insert `"Text+"` via `timeline.InsertFusionTitleIntoTimeline("Text+")`.
  - Access the inserted item's Fusion comp (`item.GetFusionCompByIndex(1)`), find the `TextPlus` tool (`comp.GetToolList(False, "TextPlus")`), set `tool.SetInput("StyledText", text)` (plus `"Size"` if `font_size` supplied and `"Red1"`/`"Green1"`/`"Blue1"` if `color` supplied).
  - Return an accurate message indicating whether the custom text/style was applied or if Resolve inserted a default Text+ requiring manual edit.

### 4.3 Customizable Adjustment Layer (`modules/magic_tools.py`)

- **Payload schema (`AdjustmentLayer`):**
  - `track_index: int = Field(default=5, ge=1, le=20)`
  - `duration_seconds: float = Field(default=5.0, ge=0.5, le=600.0)`
- **Engine fixes:**
  - Safe FPS fallback: `float(timeline.GetSetting("timelineFrameRate") or 30.0)`.
  - Safe playhead frame calculation using `time_parser.parse_time(tc, fps)` with explicit validation (`if secs is None: return False, ...`) and drop-frame awareness.
  - Ensure `track_index` video tracks exist before appending; report clearly if Resolve cannot create tracks.

### 4.4 Social Reframe (`4:5`) & Batch Rename Full Controls

- **Social Reframe:** Expose all 3 aspect ratios (`9:16` 1080×1920, `1:1` 1080×1080, `4:5` 1080×1350) in `MagicToolsPage.tsx`.
- **Batch Rename:** Expose `start_number` (default `1`) and `scope` (`"timeline"` Video Track 1 vs `"selected"` Media Pool selection) in `MagicToolsPage.tsx`.
- **Workflow preview fix (`services/workflows.py`):** Require an active timeline for `batch_rename` whenever `payload["scope"] == "timeline"` (and check selected Media Pool clips when `scope == "selected"`).

### 4.5 All 16 Resolve Marker Colors in BadWords

- Replace the hardcoded 6-color list in `MagicToolsPage.tsx` with Resolve's full 16 marker colors: `Blue`, `Cyan`, `Green`, `Yellow`, `Red`, `Pink`, `Purple`, `Fuchsia`, `Rose`, `Lavender`, `Sky`, `Mint`, `Lemon`, `Sand`, `Cocoa`, `Cream`.
- When a BadWords scan completes, auto-select/highlight the colors actually present on the timeline with their counts and durations while keeping all 16 selectable.

### 4.6 Core Resolve Engine Bug Fixes

1. **Mixed-FPS J/L Cuts (`modules/audio_tools.py`):**
   - Query the clip's source FPS (`core.get_clip_framerate(mpi)`) separately from timeline FPS (`tl_fps`).
   - Convert source-space frame offsets (`source_start`, `source_end`) using `fps_ratio = clip_fps / tl_fps` before checking retime (`abs((source_end - source_start) / fps_ratio - duration) > 2`) and before computing overlap handles (`source_amount = round(amount * fps_ratio)`).
2. **`SetSetting` string coercion (`modules/ranges.py`, `modules/timeline_tools.py`):**
   - Always pass `str(value)` to `timeline.SetSetting(key, str(value))` for `timelineFrameRate`, `timelineResolutionWidth`, and `timelineResolutionHeight`, and check return values.
3. **Silence Remover (`modules/audio_tools.py`):**
   - Add configurable `timeout_seconds: int = Field(default=600, ge=30, le=3600)` to `Silence` payload and UI.
   - Wrap each `finally` cleanup call (`StopRendering`, `DeleteRenderJob`, `LoadRenderPreset`, `DeleteRenderPreset`) in individual guarded blocks so cleanup errors never mask the real failure.
   - Keep `pydub` WAV analysis safe and non-blocking (release `native_lock` during polling and audio analysis).
4. **Media Pool & Stats (`modules/magic_tools.py`, `modules/utility_tools.py`):**
   - Null-safe `ctype = str(item.GetClipProperty("Type") or "")` in `organize_media_pool`.
   - Exclude timelines and compound clips (`"Timeline"` / `"Compound"` types) from `total_pool_clips` in `get_project_stats`.
5. **Single-Pass `master_ingest` (`services/workflows.py`, `modules/master_ingest.py`):**
   - Pass the validated ingest plan fingerprint cleanly and allow `process_master_ingest` to accept an optional pre-computed `plan` so preview → submit → execute walks the disk only once during preview and once to verify fingerprint before execution (instead of 4 redundant full walks).
   - Fix Windows Resolve auto-launch fallback (`subprocess.Popen` via Start Menu/Registry/known paths instead of broken `os.system('start "" "DaVinci Resolve"')`).

---

## 5. Desktop App (`pywebview`), Security & Integrations

### 5.1 Persistent Desktop Storage & Dynamic Port (`desktop_app.py`)

- Replace `webview.start(private_mode=True)` with `webview.start(private_mode=False, storage_path=str(Path(db.data_dir) / "webview"))` so `localStorage` (theme, favorites, saved paths, selected preset) persists across restarts on macOS and Windows.
- Bind to an open localhost port dynamically when `config.API_PORT` (default `8000`) is already occupied (`find_free_port(preferred=config.API_PORT)`), passing that exact port to both `uvicorn` and `webview.create_window(...)`.

### 5.2 Native File Picker Bridge (`desktop_app.py`, `routers/system.py`, `frontend/src/api.ts`)

- Attach a `DesktopBridge` JS API object to `webview.create_window(..., js_api=bridge)` exposing `browse(dialog_type: "file" | "folder" | "save") -> {success, path}` implemented via `window.create_file_dialog(...)` on the GUI thread.
- In `frontend/src/api.ts`, add `browsePath(type)` which checks `window.pywebview?.api?.browse` first (instant native macOS/Windows sheet without focus steal or `tk.Tk()` thread crash) and falls back to `GET /api/browse?type=...` in browser mode.
- In `routers/system.py`, fix Windows browser-mode `/api/browse` to run a small isolated Python subprocess (`python -c "import tkinter..."`) rather than invoking `tk.Tk()` inside a Starlette worker thread.

### 5.3 Centralized Path Safety (`services/path_safety.py`)

- Implement cross-platform path validation (`validate_user_path`) that:
  - Expands `~` and resolves symlinks (`Path(...).expanduser().resolve()`).
  - Rejects null bytes, NUL/device paths, and sensitive OS system directories (`/System`, `/etc`, `/private/etc`, `/usr`, `C:\Windows`, `C:\Program Files`) for write operations.
  - Enforces expected file extensions: `.json` for `/api/templates/import` & `/api/templates/export`; `.ttf`/`.otf`/`.ttc` for `/api/library/fonts/install`; existing directories for `/api/open_folder`.
- Apply `validate_user_path` across `/api/templates/import`, `/api/templates/export`, `/api/open_folder`, and `/api/library/fonts/install`.
- Fix `services/library.py`: use `path.with_name(f".{path.name}.{uuid4().hex}.tmp")` in `_save_json` and guard `scan_folder` with `_lock`.

### 5.4 Integrations Hardening (`services/integrations.py`)

- Guard all reads and writes to `_oauth` with `_oauth_lock`.
- Add `clear_openai_key()` (`POST /api/integrations/openai/clear`) that deletes the keyring secret and clears `openai_key_saved`, plus a "Remove key" button in `ConnectionsPage.tsx`.
- Make `status()` verify actual keyring/env presence when `keyring` is available rather than trusting a stale SQLite flag alone.

---

## 6. Frontend Architecture & UX Upgrades

### 6.1 Controlled React State & Clean Formatting

- Remove all `document.getElementById(...).value` DOM scraping across `MasterIngestPage`, `CutToolsPage`, `MagicToolsPage`, `ProcessPage`, `ExportPage`, and `ConnectionsPage`; replace with controlled React state (persisted via a reusable `usePersistedState` hook backed by `localStorage`).
- Update `InputField` to call `onChange` cleanly when the native/API Browse button populates a path (eliminating direct `inputEl.value = ...` mutation).
- Fix `ActionButton` unmount timer cleanup (`timeoutRef.current` saved in both `try` and `catch`).
- Format the compressed single-line JSX files (`MasterIngestPage.tsx`, `TemplatesPage.tsx`, `JobsPage.tsx`, `ConnectionsPage.tsx`, `FolderPresetBuilder.tsx`, `ReviewDialog.tsx`, `ToolWorkspace.tsx`, `Header.tsx`, `Sidebar.tsx`) into clean, readable multi-line TypeScript/JSX.
- Fix `ProcessPage.tsx` `0 dB` silence threshold parsing (`Number.isFinite` instead of `parseInt(...) || -40`) and prevent `NaN` serialization.

### 6.2 Live Timeline HUD & Render Queue Monitor

- **Live Header HUD (`Header.tsx`):** Render the active timeline's live `Timecode`, `FPS`, and `Clip Count` cleanly in the top context strip (sourced from `/api/workspace`), plus a subtle busy indicator when a Resolve job is active.
- **Live Render Queue Monitor (`ExportPage.tsx` & `JobsPage.tsx`):** Wire the existing `GET /api/render_status` endpoint into a dedicated **Deliver Render Queue** panel showing queued/rendering/completed/failed Resolve render jobs, per-job completion % progress bars, format, output path, and one-click Refresh + Start Selected Render controls.

### 6.3 Navigation, Shortcuts, Command Palette & Safety Polish

- **Command Palette Deep-Linking:** Support `{ tab, tool }` targets so selecting "Silence Remover", "Batch Clip Renamer", "Markers to Timeline", or "Client Shotlist" opens the exact section **and** activates that specific tool tab inside `ToolWorkspace`.
- **Keyboard Shortcuts (`App.tsx`):**
  - Fix the dead `Cmd/Ctrl+Shift+S` BadWords scan shortcut (remove `&& !e.shiftKey`).
  - Align `Cmd/Ctrl+1..9` with actual Sidebar tab order (`dashboard`, `master_ingest`, `cut`, `magic`, `process`, `export`, `templates`, `connections`, `jobs`).
- **Safety & UX Fixes:**
  - Pass `requiresConfirm` to "Factory Reset App" in `SettingsPage.tsx`.
  - Fix `info` toast dot color to `bg-sky-500`, add manual dismiss `×` button, and pause auto-dismiss on hover.
  - Stop mounting all 5 hidden pages on `DashboardPage`; instead render pinned tool quick-cards cleanly and show an empty-state guide when 0 favorites are pinned.
  - Move `lucide-react` from `devDependencies` to `dependencies` in `frontend/package.json`.

---

## 7. Packaging, CI & Testing Strategy

### 7.1 Unified Packaging

- Make `Clip Assassin.spec` the single source of truth for both macOS (`BUNDLE` `.app` with `app_icon.icns` and proper `CFBundleShortVersionString: "3.0.0"`) and Windows (`COLLECT` `.exe` with `icon.ico`), including all `routers.*`, `services.*`, `modules.*`, `models.*`, `runtime`, `config`, `db`, `resolve_core`, `time_parser` hidden imports and excluding dead modules.
- Update `.github/workflows/build.yml` and `build_cross_platform.py` to invoke `pyinstaller --noconfirm --clean "Clip Assassin.spec"` rather than maintaining 3 conflicting flag lists.
- Fix `build_cross_platform.py`:
  - Remove broken `--version-file=version_info.txt` (generate version file dynamically when needed or rely on spec).
  - Default macOS builds to host native architecture (allow opt-in `--universal2` flag instead of failing on native wheels).
  - Use a fixed deterministic Inno Setup `AppId` GUID (`{{8E4C7A2F-9B31-4D5E-A1C2-6F0B9E3D4A12}}`) so Windows upgrades work in-place.
- Fix `clip_assassin_installer.iss`: valid `SetupIconFile=icon.ico` syntax and version `3.0.0`.
- Move `pyinstaller>=6.5.0` from `requirements.txt` to `requirements-dev.txt`.

### 7.2 Automated & Live Testing

- **Backend `pytest` (40 → 80+ tests):**
  - Unit tests for all Resolve modules with realistic mock Resolve objects (`timeline_tools`, `audio_tools` including mixed-FPS J/L cuts and silence timeout/cleanup, `magic_tools` including watermark/title/adjustment/reframe/null-type organize, `badwords_tools`, `utility_tools`, `export_tools`, `master_ingest`).
  - API/integration tests for `/api/workspace`, `/api/events` SSE stream, `routers/*`, `path_safety.py`, SQLite WAL concurrency, `integrations.py` (key clear, OAuth lock), `library.py` atomic saves, and `desktop_app.py` dynamic port helper.
- **Frontend `vitest` + `@testing-library/react`:**
  - Add `vitest`, `jsdom`, and `@testing-library/react` to `frontend/package.json` (`npm run test`).
  - Cover `Header` live HUD, `CommandPalette` deep-linking, `InputField` browse callback, `ProcessPage` `0 dB` parsing, `MagicToolsPage` 16 marker colors + `4:5` reframe + batch rename controls, and `SettingsPage` Factory Reset confirmation.
- **CI (`.github/workflows/build.yml`):**
  - Run `ruff check`, `pytest`, `npm run build`, `npm run lint`, and `npm run test` on `ubuntu-latest`, `macos-latest`, and `windows-latest`.
  - Add a post-package smoke test verifying the packaged desktop binary starts its backend and responds `200 OK` on `/api/health`.
- **Live DaVinci Resolve Studio QA Verification (macOS):**
  - Verify against the user's installed DaVinci Resolve Studio in an isolated QA project (preserving the user's active working project), testing live connection, `/api/workspace` HUD, Watermark customization, Quick Title text, Adjustment Layer, `4:5` Reframe, Mixed-FPS J/L cut, Silence Removal, and Render Queue status.

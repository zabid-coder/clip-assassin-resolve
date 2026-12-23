# Master Ingest Pro (v3.1) Design Spec

**Date:** 2026-12-23
**Scope:** Master Folder Setup + Auto Ingest upgrade in `clip-assassin-resolve`

## 1. Default Studio Master 11-Folder Preset (`studio-master-v1`)

First/default built-in preset matching the studio reference folder structure:
1. `After Effects`
2. `BG Music`
3. `Davinci Resolve Database`
4. `Export` (optional `Drafts`/`Final` subfolders via toggle)
5. `FCPX`
6. `Illustrator`
7. `Logo`
8. `Photoshop`
9. `Production Documents`
10. `Raw Footages` (configurable layout: `Cards`, `Multi-Camera`, or `Days + Cameras` with comma-separated camera names e.g. `FX3, Drone, Handicam`)
11. `Voiceover`
*(Optional toggle: `SFX` folder.)*

Root folder uses `{date}_{client}_{project}` with empty-segment separator cleanup (`2026-12-23_MyProject` when `client` is blank). Existing built-ins (`Social Media Content`, `Commercial Production`, `Film Production`) and custom presets remain intact.

## 2. Smart Asset Routing (`services/ingest_plan.py`)

- `Raw Footages/**` → Footage `groups` (each with `id`, `folder`, `parts`, `timeline`, `files`, `file_count`, `total_bytes`, `suggested_color`).
- `separate_stills=True`: Still image files (`.png`, `.jpg`, `.jpeg`, `.tiff`, `.tif`, `.exr`, `.dng`) inside raw footage folders route to `stills_files` (`Stills / Photos` bin) rather than video timelines.
- Nested `Raw Footages/.../Audio` → `nested_audio` groups (mirrored into the shoot-day/camera bin in Resolve instead of being silently ignored).
- `BG Music/**` → `bg_music_files` → `Audio / BG Music` bin.
- `Voiceover/**` → `voiceover_files` → `Audio / Voiceover` bin.
- `SFX/**` → `sfx_files` → `Audio / SFX` bin.
- `Logo/**` (+ `Logos & Branding`, `Graphics`, `Graphics & Assets`) → `logo_files` → `Logos & Graphics` bin.
- `After Effects`, `FCPX`, `Illustrator`, `Photoshop`, `Export`, `Production Documents`, `Davinci Resolve Database`, `CacheClip` → ignored.

## 3. Pro Resolve Execution (`modules/master_ingest.py` + `services/workflows.py` + `routers/resolve.py`)

- `POST /api/ingest/scan`: returns full interactive plan (footage groups with sizes/colors, categorized asset bins, fingerprint, active Resolve project).
- Target Mode: `new_project` (versioned, applies chosen FPS/resolution) or `current_project` (incremental ingest into currently open Resolve project, skipping already-imported file paths).
- Per-group overrides: `enabled`, editable `timeline` name, `create_timeline` (Timeline vs Bin-Only), clip `color`.
- Optional `auto_color_clips` (sets distinct Resolve clip colors per camera/group) and `create_main_edit` (creates empty `01_MAIN_EDIT` timeline at chosen FPS/resolution and activates it).

## 4. Interactive Master Ingest UI (`MasterIngestPage.tsx`)

- **Folder Setup:** Defaults to `Studio Master Production`, live debounced auto-preview tree as inputs change, safe incremental folder expansion notice.
- **Auto Ingest:** Interactive Pre-Ingest Planner with Scan Folder, per-group toggles/renaming/Bin-Only switch/color badge, asset bin toggles, Target Mode (`New Project` vs `Current Project`), FPS/Resolution selectors, `Auto Camera Clip Colors`, and `Create 01_MAIN_EDIT Timeline`.

"""TDD tests for Master Ingest Pro (v3.1): Studio Master preset, smart asset routing, and incremental Resolve ingest."""
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from services.builtin_templates import get_builtin_templates, get_builtin_template_by_id
from services.template_engine import template_engine
from services.ingest_plan import plan_ingest
from modules.master_ingest import process_master_ingest
import server


REFERENCE_11_FOLDERS = {
    "After Effects",
    "BG Music",
    "Davinci Resolve Database",
    "Export",
    "FCPX",
    "Illustrator",
    "Logo",
    "Photoshop",
    "Production Documents",
    "Raw Footages",
    "Voiceover",
}


def test_studio_master_preset_is_first_default_with_exact_11_folders(tmp_path):
    templates = get_builtin_templates()
    assert templates[0].id == "studio-master-v1"
    preset = get_builtin_template_by_id("studio-master-v1")
    assert preset is not None

    # Default (blank client -> clean {date}_{project}, no double underscore)
    res = template_engine.generate_structure(
        preset,
        {"project": "Drik_Doc", "client": "", "date": "2026-12-23"},
        str(tmp_path),
    )
    assert res["success"], res["errors"]
    root = tmp_path / "2026-12-23_Drik_Doc"
    assert root.is_dir()
    top_folders = {p.name for p in root.iterdir() if p.is_dir()}
    assert top_folders == REFERENCE_11_FOLDERS

    # Multi-Camera layout with custom comma-separated camera names + SFX + Export subfolders
    res2 = template_engine.generate_structure(
        preset,
        {
            "project": "BrandFilm",
            "client": "Acme",
            "date": "2026-12-23",
            "raw_layout": "Days + Cameras",
            "shoot_days": "2",
            "camera_names": "FX3, Drone, Handicam",
            "cards_per_camera": "2",
            "include_sfx": True,
            "include_export_subfolders": True,
        },
        str(tmp_path),
    )
    assert res2["success"], res2["errors"]
    root2 = tmp_path / "2026-12-23_Acme_BrandFilm"
    assert (root2 / "Raw Footages" / "Day 01" / "FX3" / "Card 01").is_dir()
    assert (root2 / "Raw Footages" / "Day 02" / "Drone" / "Card 02").is_dir()
    assert (root2 / "Raw Footages" / "Day 02" / "Handicam" / "Card 01").is_dir()
    assert (root2 / "SFX").is_dir()
    assert (root2 / "Export" / "Drafts").is_dir()
    assert (root2 / "Export" / "Final").is_dir()


def test_plan_ingest_smart_routing_for_studio_11_folders(tmp_path):
    root = tmp_path / "2026-12-23_Studio_Project"
    # Footage + nested recorder audio + accidental still inside raw
    (root / "Raw Footages" / "Day 01" / "FX3" / "Card 01").mkdir(parents=True)
    (root / "Raw Footages" / "Day 01" / "FX3" / "Card 01" / "C0001.mp4").write_bytes(b"video-data-1")
    (root / "Raw Footages" / "Day 01" / "FX3" / "Card 01" / "slate.jpg").write_bytes(b"jpg-still")
    (root / "Raw Footages" / "Day 01" / "Audio").mkdir(parents=True)
    (root / "Raw Footages" / "Day 01" / "Audio" / "ZOOM001.wav").write_bytes(b"recorder-wav")

    # Separate studio asset folders from reference screenshot
    (root / "BG Music").mkdir(parents=True)
    (root / "BG Music" / "ambient.mp3").write_bytes(b"music-bytes")
    (root / "Voiceover").mkdir(parents=True)
    (root / "Voiceover" / "narration_take1.wav").write_bytes(b"vo-bytes")
    (root / "SFX").mkdir(parents=True)
    (root / "SFX" / "whoosh.wav").write_bytes(b"sfx-bytes")
    (root / "Logo").mkdir(parents=True)
    (root / "Logo" / "brand_white.png").write_bytes(b"logo-bytes")

    # Ignored non-media production folders
    for ign in ("After Effects", "FCPX", "Illustrator", "Photoshop", "Export", "Production Documents", "Davinci Resolve Database"):
        (root / ign).mkdir(parents=True)
        (root / ign / "ignore_me.mp4").write_bytes(b"ignored")

    plan = plan_ingest(str(root), separate_stills=True)
    assert len(plan["groups"]) == 1
    grp = plan["groups"][0]
    assert grp["timeline"] == "Day 01 · FX3 · Card 01 Timeline"
    assert grp["file_count"] == 1
    assert grp["total_bytes"] == len(b"video-data-1")
    assert grp["suggested_color"]
    assert grp["id"]

    # Smart categorized assets
    assert len(plan["bg_music_files"]) == 1
    assert len(plan["voiceover_files"]) == 1
    assert len(plan["sfx_files"]) == 1
    assert len(plan["logo_files"]) == 1
    assert len(plan["stills_files"]) == 1
    assert len(plan["nested_audio"]) == 1
    assert plan["nested_audio"][0]["parts"] == ["Raw Footages", "Day 01", "Audio"]


def test_master_ingest_incremental_current_project_dedup_and_options(tmp_path):
    root = tmp_path / "2026-12-23_Ongoing"
    card1 = root / "Raw Footages" / "FX3" / "Card 01"
    card2 = root / "Raw Footages" / "Drone" / "Card 01"
    card1.mkdir(parents=True)
    card2.mkdir(parents=True)
    f1 = card1 / "clip1.mp4"
    f2 = card2 / "drone1.mp4"
    f1.write_bytes(b"vid1")
    f2.write_bytes(b"vid2")
    (root / "Voiceover").mkdir(parents=True)
    vo = root / "Voiceover" / "vo.wav"
    vo.write_bytes(b"vo")
    (root / "Logo").mkdir(parents=True)
    logo = root / "Logo" / "logo.png"
    logo.write_bytes(b"logo")

    plan = plan_ingest(str(root), separate_stills=True)

    # Mock Resolve open project where f1 is ALREADY in Media Pool
    existing_clip = mock.Mock()
    existing_clip.GetClipProperty.side_effect = lambda k=None: str(f1) if k == "File Path" else {"File Path": str(f1)}
    root_bin = mock.Mock()
    root_bin.GetName.return_value = "Master"
    root_bin.GetClipList.return_value = [existing_clip]
    root_bin.GetSubFolderList.return_value = []

    created_bins = {}

    def add_sub(parent, name):
        b = mock.Mock()
        b.GetName.return_value = name
        b.GetClipList.return_value = []
        b.GetSubFolderList.return_value = []
        created_bins[(id(parent), name)] = b
        return b

    mp = mock.Mock()
    mp.GetRootFolder.return_value = root_bin
    mp.AddSubFolder.side_effect = add_sub
    imported_clips = []

    def fake_import(files):
        out = []
        for fp in files:
            c = mock.Mock()
            c.file_path = fp
            imported_clips.append(c)
            out.append(c)
        return out

    mp.ImportMedia.side_effect = fake_import
    created_timelines = []

    def fake_create_tl(name, clips):
        tl = mock.Mock()
        tl.GetName.return_value = name
        created_timelines.append((name, len(clips)))
        return tl

    mp.CreateTimelineFromClips.side_effect = fake_create_tl
    empty_tl = mock.Mock()
    empty_tl.GetName.return_value = "01_MAIN_EDIT"
    mp.CreateEmptyTimeline.return_value = empty_tl

    core = mock.Mock()
    core.connect.return_value = (True, "Connected")
    core.project.GetName.return_value = "Existing_Show"
    core.project.GetMediaPool.return_value = mp
    core.project.GetTimelineCount.return_value = 0
    core.unique_timeline_name.side_effect = lambda n: n
    core.media_pool = mp
    core.project_manager.CreateProject.side_effect = AssertionError("Should NOT create a new project in current_project mode!")

    drone_group = next(g for g in plan["groups"] if "Drone" in g["folder"])
    ok, msg = process_master_ingest(
        core,
        str(root),
        plan=plan,
        options={
            "target_mode": "current_project",
            "fps": "24",
            "resolution": "3840x2160",
            "auto_color_clips": True,
            "create_main_edit": True,
            "group_overrides": [
                {"id": drone_group["id"], "enabled": True, "timeline": "Aerial Selects", "create_timeline": True, "color": "Teal"}
            ],
        },
    )
    assert ok, msg
    # f1 must have been skipped as duplicate; f2, vo, logo imported
    imported_paths = {c.file_path for c in imported_clips}
    assert str(f1) not in imported_paths
    assert str(f2) in imported_paths
    assert str(vo) in imported_paths
    assert str(logo) in imported_paths
    assert ("Aerial Selects", 1) in created_timelines
    # Clip color applied on drone clip
    drone_clip = next(c for c in imported_clips if c.file_path == str(f2))
    drone_clip.SetClipColor.assert_called_with("Teal")
    # 01_MAIN_EDIT created and activated
    mp.CreateEmptyTimeline.assert_called_with("01_MAIN_EDIT")
    core.project.SetCurrentTimeline.assert_called_with(empty_tl)


def test_ingest_scan_api_endpoint(tmp_path):
    root = tmp_path / "Shoot"
    (root / "Raw Footages" / "Card 01").mkdir(parents=True)
    (root / "Raw Footages" / "Card 01" / "A001.mov").write_bytes(b"123456")
    (root / "Voiceover").mkdir(parents=True)
    (root / "Voiceover" / "vo.wav").write_bytes(b"1234")
    (root / "Logo").mkdir(parents=True)
    (root / "Logo" / "logo.png").write_bytes(b"12")

    with mock.patch.object(server.engine, "refresh", return_value=False), TestClient(server.app) as client:
        res = client.post("/api/ingest/scan", json={"master_folder_path": str(root), "separate_stills": True})
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["success"] is True
        assert len(data["groups"]) == 1
        assert data["assets"]["voiceover"]["count"] == 1
        assert data["assets"]["logos"]["count"] == 1

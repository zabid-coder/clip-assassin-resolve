"""Task 4 tests: Pro Editorial Controls and DaVinci Resolve engine bug fixes."""
import threading
import time
from unittest import mock

from modules import audio_tools, magic_tools, ranges, timeline_tools, utility_tools, master_ingest
from services import workflows


def test_watermark_passes_list_checks_add_track_and_applies_custom_transform(tmp_path):
    img = tmp_path / "logo.png"
    img.write_bytes(b"png")

    core = mock.Mock()
    tl = mock.Mock()
    tl.GetStartFrame.return_value = 0
    tl.GetEndFrame.return_value = 300
    tl.GetTrackCount.return_value = 2
    tl.GetSetting.side_effect = lambda k: "1920" if "Width" in k else "1080"
    core.project.GetCurrentTimeline.return_value = tl

    mpi = mock.Mock()
    mpi.GetClipProperty.return_value = {"Frames": "150"}
    core.resolve.GetMediaStorage.return_value.AddItemListToMediaPool.return_value = [mpi]

    # Case 1: AddTrack returns False -> must abort without overwriting existing track
    tl.AddTrack.return_value = False
    ok, msg = timeline_tools.apply_watermark_track(core, str(img))
    assert not ok
    assert "track" in msg.lower()
    core.resolve.GetMediaStorage.return_value.AddItemListToMediaPool.assert_called_with([str(img)])

    # Case 2: AddTrack succeeds, custom bottom-left + opacity 65% + scale 0.25
    tl.AddTrack.return_value = True
    item1 = mock.Mock()
    item1.GetDuration.return_value = 150
    item2 = mock.Mock()
    item2.GetDuration.return_value = 150
    core.media_pool.AppendToTimeline.side_effect = [[item1], [item2]]

    compound = mock.Mock()
    compound.SetProperty.return_value = True
    tl.CreateCompoundClip.return_value = compound

    ok, msg = timeline_tools.apply_watermark_track(
        core, str(img), position="bottom-left", scale=0.25, opacity=65.0, margin_pct=8.0
    )
    assert ok, msg
    props = {call.args[0]: call.args[1] for call in compound.SetProperty.call_args_list}
    assert props["ZoomX"] == 0.25
    assert props["ZoomY"] == 0.25
    assert props["Opacity"] == 65.0
    assert props["Pan"] < 0  # left side
    assert props["Tilt"] < 0  # bottom side


def test_quick_title_sets_styled_text_size_and_color():
    core = mock.Mock()
    tl = mock.Mock()
    core.project.GetCurrentTimeline.return_value = tl

    tool = mock.Mock()
    comp = mock.Mock()
    comp.GetToolList.return_value = {1: tool}
    item = mock.Mock()
    item.GetFusionCompByIndex.return_value = comp
    tl.InsertFusionTitleIntoTimeline.return_value = item

    ok, msg = magic_tools.add_quick_title(core, text="Chapter One", font_size=0.12, color="#ff8000")
    assert ok, msg
    assert "Chapter One" in msg
    calls = {c.args[0]: c.args[1] for c in tool.SetInput.call_args_list}
    assert calls["StyledText"] == "Chapter One"
    assert calls["Size"] == 0.12
    assert abs(calls["Red1"] - 1.0) < 0.01
    assert abs(calls["Green1"] - (128 / 255)) < 0.01
    assert abs(calls["Blue1"] - 0.0) < 0.01


def test_adjustment_layer_custom_track_duration_and_safe_fps():
    core = mock.Mock()
    tl = mock.Mock()
    core.project.GetCurrentTimeline.return_value = tl
    core.get_clip_by_name.return_value = mock.Mock()

    # Unparseable timecode returns clean error instead of TypeError
    tl.GetSetting.return_value = ""
    tl.GetCurrentTimecode.return_value = "invalid-tc"
    ok, msg = magic_tools.add_adjustment_layer(core, track_index=3, duration_seconds=8.0)
    assert not ok
    assert "timecode" in msg.lower()

    # Valid timecode on custom track 3 with 8s duration at default 30fps
    tl.GetCurrentTimecode.return_value = "00:00:10:00"
    tl.GetTrackCount.return_value = 3
    core.media_pool.AppendToTimeline.return_value = [mock.Mock()]
    ok, msg = magic_tools.add_adjustment_layer(core, track_index=3, duration_seconds=8.0)
    assert ok, msg
    info = core.media_pool.AppendToTimeline.call_args.args[0][0]
    assert info["trackIndex"] == 3
    assert info["endFrame"] == 240
    assert info["recordFrame"] == 300


def test_jl_cuts_supports_mixed_fps_clip_in_24fps_timeline():
    core = mock.Mock()
    source = mock.Mock()
    source.GetName.return_value = "Edit"
    source.GetStartFrame.return_value = 0
    source.GetSetting.return_value = "24"
    core.project.GetCurrentTimeline.return_value = source
    core.unique_timeline_name.return_value = "J-Cut - Edit"

    # Two 48-frame (2s) clips on a 24fps timeline whose source media is 48fps (96 source frames each)
    def make_clip(start, end, src_start, src_end, left_offset):
        c = mock.Mock()
        c.GetStart.return_value = start
        c.GetEnd.return_value = end
        c.GetDuration.return_value = end - start
        c.GetSourceStartFrame.return_value = src_start
        c.GetSourceEndFrame.return_value = src_end
        c.GetLeftOffset.return_value = left_offset
        c.GetRightOffset.return_value = 24
        c.GetMediaPoolItem.return_value = mock.Mock()
        c.GetProperty.return_value = {}
        return c

    a1 = make_clip(0, 48, 0, 96, 0)
    a2 = make_clip(48, 96, 40, 136, 20)
    v1 = make_clip(0, 48, 0, 96, 0)
    v2 = make_clip(48, 96, 40, 136, 20)
    source.GetItemListInTrack.side_effect = lambda kind, idx: [a1, a2] if kind == "audio" else [v1, v2]
    core.get_clip_framerate.return_value = 48.0

    dup = mock.Mock()
    dup.GetName.return_value = "J-Cut - Edit"
    dup.GetItemListInTrack.return_value = []
    dup.DeleteClips.return_value = True
    dup.GetTrackCount.return_value = 1
    dup.AddTrack.return_value = True
    source.DuplicateTimeline.return_value = dup

    def fake_append(items):
        seg = items[0]
        # Resolve returns duration in timeline frames: (endFrame - startFrame) / 2
        res = mock.Mock()
        res.GetDuration.return_value = round((seg["endFrame"] - seg["startFrame"]) / 2)
        return [res]

    core.media_pool.AppendToTimeline.side_effect = fake_append

    ok, msg = audio_tools.apply_jl_cuts(core, cut_type="j", overlap_frames=10)
    assert ok, msg
    second_call = core.media_pool.AppendToTimeline.call_args_list[1].args[0][0]
    # 10 timeline frames at 24fps = 20 source frames at 48fps
    assert second_call["startFrame"] == 20
    assert second_call["endFrame"] == 136
    assert second_call["recordFrame"] == 38


def test_ranges_and_merge_coerce_set_setting_to_string():
    core, source = mock.Mock(), mock.Mock()
    source.GetStartFrame.return_value = 0
    source.GetEndFrame.return_value = 100
    source.GetSetting.side_effect = lambda k: 24.0 if "Rate" in k else 1920
    source.GetStartTimecode.return_value = "01:00:00:00"
    core.unique_timeline_name.return_value = "Out"
    new_tl = mock.Mock()
    core.media_pool.CreateEmptyTimeline.return_value = new_tl
    appended = mock.Mock()
    appended.GetDuration.return_value = 50
    core.media_pool.AppendToTimeline.return_value = [appended]

    ok, _ = ranges.assemble_ranges(core, source, [(0, 50)], "Out")
    assert ok
    for call in new_tl.SetSetting.call_args_list:
        assert isinstance(call.args[1], str), f"Expected str, got {type(call.args[1])} for {call.args[0]}"


def test_organize_media_pool_handles_none_type_and_stats_excludes_timelines():
    core = mock.Mock()
    clip_none = mock.Mock()
    clip_none.GetClipProperty.return_value = None
    clip_vid = mock.Mock()
    clip_vid.GetClipProperty.return_value = "Video"
    root = mock.Mock()
    root.GetClipList.return_value = [clip_none, clip_vid]
    root.GetSubFolderList.return_value = []
    core.media_pool.GetRootFolder.return_value = root
    core.media_pool.AddSubFolder.side_effect = lambda parent, name: mock.Mock()

    ok, msg = magic_tools.organize_media_pool(core)
    assert ok, msg
    assert "1 Video" in msg

    # Stats should exclude Timeline and Compound clips from pool media count
    tl_clip = mock.Mock()
    tl_clip.GetClipProperty.return_value = "Timeline"
    real_clip = mock.Mock()
    real_clip.GetClipProperty.return_value = "Video + Audio"
    root.GetClipList.return_value = [tl_clip, real_clip]
    core.project.GetName.return_value = "Demo"
    core.project.GetTimelineCount.return_value = 0
    stats = utility_tools.get_project_stats(core)
    assert stats["success"] is True
    assert stats["total_pool_clips"] == 1


def test_workflows_preview_checks_timeline_for_batch_rename_and_new_models():
    engine = mock.Mock()
    engine.project = mock.Mock()
    engine.project.GetName.return_value = "Demo"
    engine.project.GetUniqueId.return_value = "p1"
    engine.project.GetCurrentTimeline.return_value = None

    prev = workflows.preview(engine, "batch_rename", {"prefix": "Shot", "start_number": 5, "scope": "timeline"})
    assert not prev["ready"]
    assert any("timeline" in e.lower() for e in prev["errors"])

    # Validating new Pro Editorial Control models
    wm = workflows.validate(
        "apply_watermark",
        {"image_path": "/tmp/logo.png", "position": "bottom-left", "scale": 0.2, "opacity": 80, "margin_pct": 4},
    )
    assert wm["position"] == "bottom-left"
    qt = workflows.validate("add_title", {"text": "Intro", "font_size": 0.1, "color": "#ffffff"})
    assert qt["text"] == "Intro"
    adj = workflows.validate("add_adjustment_layer", {"track_index": 3, "duration_seconds": 10})
    assert adj["track_index"] == 3
    sil = workflows.validate("silence_remove", {"threshold_db": 0, "timeout_seconds": 900})
    assert sil["threshold_db"] == 0 and sil["timeout_seconds"] == 900

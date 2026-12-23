from time_parser import parse_timecodes


def _seconds_to_frames(seconds, fps):
    return int(round(seconds * fps))


def cut_video(core, timecodes_text, reverse_mode=False, target_clip_name=""):
    from modules.ranges import assemble_ranges, normalize_ranges, invert_ranges
    if not core.project: return False, "Connect to a Resolve project first."
    timeline = core.project.GetCurrentTimeline()
    if not timeline: return False, "No active timeline found."
    fps = float(timeline.GetSetting("timelineFrameRate") or 30)
    ranges, errors = parse_timecodes(timecodes_text, fps)
    if errors: return False, "; ".join(errors)
    if not ranges: return False, "Enter at least one valid time range."
    duration = timeline.GetEndFrame() - timeline.GetStartFrame()
    ranges = normalize_ranges([(_seconds_to_frames(a, fps), _seconds_to_frames(b, fps)) for a,b in ranges], duration)
    if not ranges: return False, "Time ranges are outside this timeline."
    if target_clip_name:
        origin = timeline.GetStartFrame()
        matches = [(item.GetStart()-origin, item.GetEnd()-origin) for item in timeline.GetItemListInTrack("video", 1) or []
                   if target_clip_name.lower() in item.GetName().lower()]
        ranges = normalize_ranges([(max(a,c), min(b,d)) for a,b in ranges for c,d in matches if max(a,c)<min(b,d)], duration)
        if not ranges: return False, "No matching clips overlap these time ranges."
    keep = ranges if reverse_mode else invert_ranges(ranges, duration)
    return assemble_ranges(core, timeline, keep, ("Selected - " if reverse_mode else "Cut - ") + timeline.GetName())


def _extract_items(core, timeline, items, name):
    from modules.ranges import assemble_ranges
    origin = timeline.GetStartFrame()
    return assemble_ranges(core, timeline, [(i.GetStart()-origin, i.GetEnd()-origin) for i in items], name)


def pick_clips_from_timeline(core, names_text):
    if not core.project: return False, "Connect to a Resolve project first."
    timeline = core.project.GetCurrentTimeline()
    if not timeline: return False, "No active timeline found."
    import re
    terms = [term.strip().lower() for term in names_text.split(",") if term.strip()]
    if not terms: return False, "Enter clip names or number ranges."
    matched = []
    for index, item in enumerate(timeline.GetItemListInTrack("video", 1) or [], 1):
        name = item.GetName().lower()
        for term in terms:
            number_range = re.fullmatch(r"(\d+)\s*-\s*(\d+)", term)
            if number_range:
                first, last = map(int, number_range.groups())
                found = first <= index <= last
            elif term.isdigit(): found = index == int(term)
            else: found = term in name
            if found:
                matched.append(item)
                break
    if not matched: return False, "No matching clips found."
    return _extract_items(core, timeline, matched, "Picked Clips - " + timeline.GetName())


def merge_timelines(core, names_text):
    if not core.project: return False, "Connect to a Resolve project first."
    names = list(dict.fromkeys(n.strip() for n in names_text.split(',') if n.strip()))
    timelines = {t.GetName(): t for t in [core.project.GetTimelineByIndex(i) for i in range(1, core.project.GetTimelineCount()+1)] if t}
    if not names or any(n not in timelines for n in names): return False, "Select existing timelines to merge."
    original = core.project.GetCurrentTimeline()
    sources = [timelines[n] for n in names]
    fps = sources[0].GetSetting("timelineFrameRate")
    if any(t.GetSetting("timelineFrameRate") != fps for t in sources): return False, "Merge requires timelines with the same frame rate."
    clips = []
    for t in sources:
        duration = int(t.GetEndFrame()-t.GetStartFrame())
        if duration > 0:
            clips.append({"mediaPoolItem": t.GetMediaPoolItem(), "startFrame": 0, "endFrame": duration})
    if not clips or any(not c["mediaPoolItem"] for c in clips): return False, "Selected timelines are empty or unavailable."
    new = core.media_pool.CreateEmptyTimeline(core.unique_timeline_name("Master Merged Timeline"))
    if not new: return False, "Could not create merged timeline."
    core.project.SetCurrentTimeline(new)
    new.SetSetting("useCustomSettings", "1")
    new.SetSetting("timelineFrameRate", str(fps))
    for key in ("timelineResolutionWidth", "timelineResolutionHeight"):
        val = sources[0].GetSetting(key)
        if val is not None:
            new.SetSetting(key, str(val))
    for info in clips:
        if not core.media_pool.AppendToTimeline([info]):
            if original: core.project.SetCurrentTimeline(original)
            core.media_pool.DeleteTimelines([new])
            return False, "Could not append a timeline; output removed."
    return True, f"Merged {len(clips)} timelines in selected order into '{new.GetName()}'."


def markers_to_timeline(core, target_color):
    if not core.project: return False, "Connect to a Resolve project first."
    timeline = core.project.GetCurrentTimeline()
    if not timeline: return False, "No timeline open."
    markers = timeline.GetMarkers() or {}
    origin = timeline.GetStartFrame()
    matched = [item for item in timeline.GetItemListInTrack("video", 1) or []
               if any((target_color == "All" or data['color'] == target_color)
                      and item.GetStart() <= origin+int(frame) < item.GetEnd() for frame,data in markers.items())]
    if not matched: return False, f"No clips found with {target_color} markers."
    return _extract_items(core, timeline, matched, f"Extracted {target_color} Markers")


def filter_by_flag(core, target_color):
    if not core.project: return False, "Connect to a Resolve project first."
    timeline = core.project.GetCurrentTimeline()
    if not timeline: return False, "No timeline open."
    matched = [item for item in timeline.GetItemListInTrack("video", 1) or [] if target_color in (item.GetFlagList() or [])]
    if not matched: return False, f"No clips found with {target_color} flags."
    return _extract_items(core, timeline, matched, f"Extracted {target_color} Flags")

def apply_watermark_track(
    core,
    image_path,
    position="top-right",
    scale=0.17,
    opacity=100.0,
    margin_pct=5.0,
):
    import os
    try:
        if not os.path.exists(image_path):
            return False, "Image file not found."
        if position not in ("top-right", "top-left", "bottom-right", "bottom-left", "center"):
            return False, "Choose top-right, top-left, bottom-right, bottom-left, or center."
        if not (0.05 <= float(scale) <= 1.0):
            return False, "Watermark scale must be between 0.05 and 1.0."
        if not (5.0 <= float(opacity) <= 100.0):
            return False, "Watermark opacity must be between 5 and 100."
        if not (0.0 <= float(margin_pct) <= 30.0):
            return False, "Watermark margin must be between 0 and 30 percent."

        timeline = core.project.GetCurrentTimeline()
        if not timeline:
            return False, "No timeline open."

        media_storage = core.resolve.GetMediaStorage()
        items = media_storage.AddItemListToMediaPool([image_path])
        if not items:
            return False, "Could not import watermark image into Media Pool."
        watermark_mpi = items[0]

        if not timeline.AddTrack("video"):
            return False, "Could not create a new video track for the watermark overlay."
        top_track = timeline.GetTrackCount("video")

        start_frame = int(timeline.GetStartFrame())
        end_frame = int(timeline.GetEndFrame())
        if end_frame <= start_frame:
            return False, "Timeline is empty."

        # Probe first append to learn Resolve's actual still duration (e.g. 5s = 120f @ 24fps)
        all_appended_items = []
        first_batch = core.media_pool.AppendToTimeline([{
            "mediaPoolItem": watermark_mpi,
            "startFrame": 0,
            "endFrame": end_frame - start_frame,
            "trackIndex": top_track,
            "recordFrame": start_frame,
        }]) or []
        first_valid = [item for item in first_batch if item is not None]
        all_appended_items.extend(first_valid)
        first_dur = sum(int(item.GetDuration() or 0) for item in first_valid)

        cursor = start_frame + first_dur
        if first_dur > 0 and cursor < end_frame:
            descriptors = []
            while cursor < end_frame:
                seg_len = min(first_dur, end_frame - cursor)
                descriptors.append({
                    "mediaPoolItem": watermark_mpi,
                    "startFrame": 0,
                    "endFrame": seg_len,
                    "trackIndex": top_track,
                    "recordFrame": cursor,
                })
                cursor += seg_len

            for idx in range(0, len(descriptors), 50):
                batch = descriptors[idx:idx + 50]
                appended = core.media_pool.AppendToTimeline(batch) or []
                valid = [item for item in appended if item is not None]
                if not valid:
                    break
                all_appended_items.extend(valid)

        covered = sum(int(item.GetDuration() or 0) for item in all_appended_items)
        if not all_appended_items or covered < (end_frame - start_frame):
            return False, "Watermark could not cover the full timeline. Inspect the new overlay track."

        target_item = (
            timeline.CreateCompoundClip(all_appended_items, {"name": "Watermark Overlay"})
            if len(all_appended_items) > 1
            else all_appended_items[0]
        )
        if not target_item:
            return False, "Watermark clips were added, but Resolve could not create the compound clip."

        w = float(timeline.GetSetting("timelineResolutionWidth") or 1920.0)
        h = float(timeline.GetSetting("timelineResolutionHeight") or 1080.0)
        zoom = float(scale)
        margin_x = w * (float(margin_pct) / 100.0)
        margin_y = h * (float(margin_pct) / 100.0)
        offset_x = max(0.0, (w * (1.0 - zoom) / 2.0) - margin_x)
        offset_y = max(0.0, (h * (1.0 - zoom) / 2.0) - margin_y)

        pan_map = {
            "top-right": (offset_x, offset_y),
            "top-left": (-offset_x, offset_y),
            "bottom-right": (offset_x, -offset_y),
            "bottom-left": (-offset_x, -offset_y),
            "center": (0.0, 0.0),
        }
        pan, tilt = pan_map[position]

        transform_props = {
            "ZoomX": zoom,
            "ZoomY": zoom,
            "Pan": round(pan, 2),
            "Tilt": round(tilt, 2),
            "Opacity": float(opacity),
        }
        failed_props = []
        for prop_key, prop_val in transform_props.items():
            if target_item.SetProperty(prop_key, prop_val) is False:
                failed_props.append(prop_key)
        if failed_props:
            return (
                False,
                f"Watermark added on Track {top_track}, but Resolve rejected transform properties: {', '.join(failed_props)}.",
            )

        return (
            True,
            f"Watermark added on Track {top_track} ({position}, scale {int(round(zoom * 100))}%, opacity {int(round(float(opacity)))}%).",
        )
    except Exception as e:
        return False, f"Error: {str(e)}"

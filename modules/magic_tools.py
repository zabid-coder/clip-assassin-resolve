def organize_media_pool(core):
    """Organize the root media pool into Video, Audio, and Image bins"""
    if not core.media_pool:
        return False, "Not connected to Media Pool"
        
    try:
        root_folder = core.media_pool.GetRootFolder()
        items = root_folder.GetClipList()
        if not items:
            return True, "No loose clips in Root Folder to organize."
            
        folders = root_folder.GetSubFolderList()
        folder_map = {f.GetName(): f for f in folders}
        
        for cat in ["Video", "Audio", "Images"]:
            if cat not in folder_map:
                folder_map[cat] = core.media_pool.AddSubFolder(root_folder, cat)
        
        v_clips, a_clips, i_clips = [], [], []
        
        for item in items:
            ctype = str(item.GetClipProperty("Type") or "")
            if "Video" in ctype:
                v_clips.append(item)
            elif "Audio" in ctype:
                a_clips.append(item)
            elif "Still" in ctype or "Image" in ctype:
                i_clips.append(item)
                
        if v_clips: core.media_pool.MoveClips(v_clips, folder_map["Video"])
        if a_clips: core.media_pool.MoveClips(a_clips, folder_map["Audio"])
        if i_clips: core.media_pool.MoveClips(i_clips, folder_map["Images"])
        
        return True, f"Organized: {len(v_clips)} Video, {len(a_clips)} Audio, {len(i_clips)} Images."
    except Exception as e:
        return False, f"Error organizing: {e}"

def create_social_timeline(core, format="9:16"):
    """Duplicate current timeline and set it to 1080x1920 (9:16) or 1080x1080 (1:1)"""
    if not core.project:
        return False, "No project connected"
        
    timeline = core.project.GetCurrentTimeline()
    if not timeline:
        return False, "No active timeline"
        
    try:
        sizes = {"9:16": ("1080", "1920"), "1:1": ("1080", "1080"), "4:5": ("1080", "1350")}
        if format not in sizes: return False, "Choose 9:16, 1:1, or 4:5."
        width, height = sizes[format]
        name = core.unique_timeline_name(timeline.GetName() + "_" + format.replace(":", "x"))
        duplicate = timeline.DuplicateTimeline(name)
        if not duplicate: return False, "Could not duplicate the timeline."
        core.project.SetCurrentTimeline(duplicate)
        settings = {"useCustomSettings": "1", "timelineResolutionWidth": width, "timelineResolutionHeight": height}
        if not all(duplicate.SetSetting(key, value) for key, value in settings.items()):
            core.project.SetCurrentTimeline(timeline)
            core.media_pool.DeleteTimelines([duplicate])
            return False, "Resolve rejected the custom resolution."
        for track in range(1, duplicate.GetTrackCount("video")+1):
            for item in duplicate.GetItemListInTrack("video", track) or []:
                # Skip Fusion titles / generators that have no MediaPoolItem and don't support Scaling
                if item.GetMediaPoolItem() is None:
                    continue
                if not item.SetProperty("Scaling", 3):
                    return False, f"Created '{name}', but Resolve rejected scale-to-crop on a clip."
        return True, f"Created '{name}' at {width} × {height}."
    except Exception as e:
        return False, str(e)

def auto_sync_audio(core):
    """Sync audio for selected Media Pool items based on waveform"""
    try:
        if not core.media_pool:
            return False, "Not connected to Media Pool."
            
        selected_clips = core.media_pool.GetSelectedClips()
        if not selected_clips:
            return False, "Please select at least one video and one audio clip in the Media Pool."
            
        clips_list = []
        if isinstance(selected_clips, dict):
            clips_list = list(selected_clips.values())
        elif isinstance(selected_clips, list):
            clips_list = selected_clips
            
        if len(clips_list) < 2:
            return False, "Need at least 2 clips selected to sync audio."
            
        # 1 = resolve.AUDIO_SYNC_WAVEFORM
        success = core.media_pool.AutoSyncAudio(clips_list, {"syncMode": core.resolve.AUDIO_SYNC_WAVEFORM, "retainEmbeddedAudio": True, "retainVideoMetadata": True})
        
        if success:
            return True, f"✓ Successfully synced audio for {len(clips_list)} clips based on waveform."
        else:
            return False, "Failed to auto-sync. Ensure clips have matching audio waveforms."
            
    except Exception as e:
        return False, f"Error syncing audio: {str(e)}"
        
def add_quick_title(core, text="New Title", font_size=None, color=None):
    """Add a Text+ Fusion title at the current playhead and apply custom text/style."""
    timeline = core.project.GetCurrentTimeline()
    if not timeline:
        return False, "No active timeline"

    title_text = (text or "").strip() or "New Title"
    try:
        item = timeline.InsertFusionTitleIntoTimeline("Text+")
        if not item:
            return False, "Failed to insert Title. Is the playhead at a valid point?"

        styled = False
        try:
            comp = item.GetFusionCompByIndex(1)
            tools = comp.GetToolList(False, "TextPlus") if comp else None
            tool_list = list(tools.values()) if isinstance(tools, dict) else list(tools or [])
            if tool_list:
                text_tool = tool_list[0]
                text_tool.SetInput("StyledText", title_text)
                if font_size is not None:
                    text_tool.SetInput("Size", float(font_size))
                if color and isinstance(color, str) and len(color) == 7 and color.startswith("#"):
                    r = int(color[1:3], 16) / 255.0
                    g = int(color[3:5], 16) / 255.0
                    b = int(color[5:7], 16) / 255.0
                    text_tool.SetInput("Red1", r)
                    text_tool.SetInput("Green1", g)
                    text_tool.SetInput("Blue1", b)
                styled = True
        except Exception:
            styled = False

        if styled:
            return True, f"Quick Title '{title_text}' added at playhead."
        return True, "Quick Title inserted at playhead (Fusion Text+ styling requires manual edit)."
    except Exception as e:
        return False, f"Error adding title: {e}"


def add_adjustment_layer(core, track_index=5, duration_seconds=5.0):
    """Inserts an 'Adjustment Clip' onto the chosen video track at playhead without rippling."""
    timeline = core.project.GetCurrentTimeline()
    if not timeline:
        return False, "No active timeline"

    try:
        import time_parser

        track_num = int(track_index)
        dur_secs = float(duration_seconds)
        if not (1 <= track_num <= 20):
            return False, "Track index must be between 1 and 20."
        if not (0.5 <= dur_secs <= 600.0):
            return False, "Duration must be between 0.5 and 600 seconds."

        adj_clip = core.get_clip_by_name("Adjustment Clip")
        if not adj_clip:
            return False, "Please add an 'Adjustment Clip' to your Media Pool. (Effects insertion cannot target a specific track without shifting footage)."

        fps = float(timeline.GetSetting("timelineFrameRate") or 30.0)
        tc = timeline.GetCurrentTimecode()
        secs = time_parser.parse_time(tc, fps) if tc else None
        if secs is None:
            return False, f"Could not parse current timeline timecode: '{tc}'."
        record_frame = int(round(secs * fps))
        duration = max(1, int(round(fps * dur_secs)))

        while timeline.GetTrackCount("video") < track_num:
            if not timeline.AddTrack("video"):
                return False, f"Could not create Video Track {track_num}."

        append_info = [{
            "mediaPoolItem": adj_clip,
            "startFrame": 0,
            "endFrame": duration,
            "trackIndex": track_num,
            "recordFrame": record_frame,
        }]

        res = core.media_pool.AppendToTimeline(append_info)
        if not res:
            return False, f"Failed to append to Track {track_num}. Make sure the track exists or can be created."

        return True, f"Adjustment Layer ({dur_secs:g}s) added at playhead on Track {track_num}."
    except Exception as e:
        return False, f"Error adding Adjustment Layer: {e}"

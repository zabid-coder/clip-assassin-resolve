import { Camera, FolderTree, PenLine, Smartphone, Type, Combine, Link, Wand2 } from 'lucide-react'
import { ActionButton, FeatureCard, InputField, SelectField } from '../components/ui'
import { usePersistedState } from '../hooks/usePersistedState'
import type { AppContext, BadWordsScanResponse } from '../types/api'

const RESOLVE_MARKER_COLORS = [
  'Blue',
  'Cyan',
  'Green',
  'Yellow',
  'Red',
  'Pink',
  'Purple',
  'Fuchsia',
  'Rose',
  'Lavender',
  'Sky',
  'Mint',
  'Lemon',
  'Sand',
  'Cocoa',
  'Cream',
] as const

const MARKER_BADGE_STYLES: Record<string, string> = {
  Red: 'bg-red-500/20 border-red-500/40 text-red-300',
  Blue: 'bg-blue-500/20 border-blue-500/40 text-blue-300',
  Green: 'bg-green-500/20 border-green-500/40 text-green-300',
  Yellow: 'bg-yellow-500/20 border-yellow-500/40 text-yellow-300',
  Purple: 'bg-purple-500/20 border-purple-500/40 text-purple-300',
  Cyan: 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300',
  Pink: 'bg-pink-500/20 border-pink-500/40 text-pink-300',
  Rose: 'bg-rose-500/20 border-rose-500/40 text-rose-300',
  Fuchsia: 'bg-fuchsia-500/20 border-fuchsia-500/40 text-fuchsia-300',
  Lavender: 'bg-violet-500/20 border-violet-500/40 text-violet-300',
  Sky: 'bg-sky-500/20 border-sky-500/40 text-sky-300',
  Mint: 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300',
  Lemon: 'bg-lime-500/20 border-lime-500/40 text-lime-300',
  Sand: 'bg-amber-500/20 border-amber-500/40 text-amber-300',
  Cocoa: 'bg-orange-900/30 border-orange-500/40 text-orange-200',
  Cream: 'bg-stone-200/15 border-stone-200/35 text-stone-200',
}

interface Props {
  API_BASE: string
  isDashboard: boolean
  favorites: string[]
  toggleFavorite: (id: string) => void
  loading: Record<string, boolean>
  setLoading: React.Dispatch<React.SetStateAction<Record<string, boolean>>>
  context: AppContext
  bwScan: BadWordsScanResponse | null
  setBwScan: (v: BadWordsScanResponse) => void
  bwColors: Record<string, boolean>
  setBwColors: React.Dispatch<React.SetStateAction<Record<string, boolean>>>
  runTask: (endpoint: string, payload: Record<string, unknown>, buttonId: string) => unknown
  addLog: (msg: string, type: 'info' | 'success' | 'error') => void
}

export function MagicToolsPage({
  API_BASE,
  isDashboard,
  favorites,
  toggleFavorite,
  loading,
  setLoading,
  context,
  bwScan,
  setBwScan,
  bwColors,
  setBwColors,
  runTask,
  addLog,
}: Props) {
  const [renamePrefix, setRenamePrefix] = usePersistedState('renamePrefix', '')
  const [renameStart, setRenameStart] = usePersistedState('renameStart', '1')
  const [renameScope, setRenameScope] = usePersistedState('renameScope', 'timeline')

  const [titleText, setTitleText] = usePersistedState('quickTitleText', 'New Title')
  const [titleSize, setTitleSize] = usePersistedState('quickTitleSize', '0.08')
  const [titleColor, setTitleColor] = usePersistedState('quickTitleColor', '#ffffff')

  const [adjTrack, setAdjTrack] = usePersistedState('adjTrackIndex', '5')
  const [adjDuration, setAdjDuration] = usePersistedState('adjDurationSec', '5')

  const detectedColors = bwScan?.success
    ? RESOLVE_MARKER_COLORS.filter((c) => bwScan.summary[c])
    : []

  return (
    <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 grid grid-cols-1 md:grid-cols-2 gap-5 items-start">
      <FeatureCard
        hidden={isDashboard && !favorites.includes('snapshot')}
        id="snapshot"
        isFavorite={favorites.includes('snapshot')}
        onToggleFavorite={() => toggleFavorite('snapshot')}
        description="Saves a full backup of your current timeline before you run destructive tools."
        className="md:col-span-2 ring-1 ring-brand-primary/30 shadow-xl shadow-brand-primary/20"
        title="Timeline Snapshot"
        icon={<Camera size={18} />}
        category="magic"
        helpText="Creates a backup copy of the active timeline. Keep this copy before editing; switch back to it when you need the original sequence."
      >
        <div className="tool-action-slot">
          <ActionButton
            text="Save Snapshot"
            category="magic"
            variant="primary"
            isLoading={loading['snapshot']}
            disabled={!context.current_timeline}
            title={!context.current_timeline ? 'Requires an active timeline' : undefined}
            onClick={() => runTask('snapshot', {}, 'snapshot')}
          />
        </div>
      </FeatureCard>

      <FeatureCard
        hidden={isDashboard && !favorites.includes('magic_bin_organizer')}
        id="magic_bin_organizer"
        isFavorite={favorites.includes('magic_bin_organizer')}
        onToggleFavorite={() => toggleFavorite('magic_bin_organizer')}
        description="Sorts your Media Pool into video, audio, and image bins automatically."
        className="md:col-span-2 ring-1 ring-brand-primary/30 shadow-xl shadow-brand-primary/20"
        title="Magic Bin Organizer"
        icon={<FolderTree size={18} />}
        category="organize"
        helpText="Scans the root Media Pool and automatically moves loose Video, Audio, and Image files into standard organized Bins."
      >
        <div className="tool-action-slot">
          <ActionButton
            text="Organize Media Pool"
            category="organize"
            variant="primary"
            isLoading={loading['magic_bins']}
            onClick={() => runTask('organize_bins', {}, 'magic_bins')}
          />
        </div>
      </FeatureCard>

      <FeatureCard
        hidden={isDashboard && !favorites.includes('batch_clip_renamer')}
        id="batch_clip_renamer"
        isFavorite={favorites.includes('batch_clip_renamer')}
        onToggleFavorite={() => toggleFavorite('batch_clip_renamer')}
        description="Renames timeline clips on V1 or selected Media Pool clips sequentially."
        warning="This modifies clip names directly. Use Timeline Snapshot first if unsure."
        title="Batch Clip Renamer"
        icon={<PenLine size={18} />}
        category="destructive"
        helpText="Rename clips on Video Track 1 or selected Media Pool clips with a custom prefix and starting number (e.g. Interview_001)."
      >
        <div className="tool-settings-layout">
          <div className="responsive-fields">
            <InputField
              id="renamePrefix"
              label="Name prefix"
              placeholder="e.g. Interview"
              value={renamePrefix}
              onChange={setRenamePrefix}
            />
            <InputField
              id="renameStart"
              label="Start number"
              type="number"
              min={1}
              placeholder="1"
              value={renameStart}
              onChange={setRenameStart}
            />
            <SelectField
              id="renameScope"
              label="Target scope"
              value={renameScope}
              onChange={setRenameScope}
              options={[
                { value: 'timeline', label: 'Timeline (Video Track 1)' },
                { value: 'selected', label: 'Selected Media Pool Clips' },
              ]}
            />
          </div>
          <div className="tool-action-slot">
            <ActionButton
              text="Rename Clips"
              isLoading={loading['rename']}
              category="destructive"
              variant="primary"
              onClick={() =>
                runTask(
                  'batch_rename',
                  {
                    prefix: renamePrefix.trim(),
                    start_number: Math.max(1, Number.parseInt(renameStart, 10) || 1),
                    scope: renameScope,
                  },
                  'rename'
                )
              }
            />
          </div>
        </div>
      </FeatureCard>

      <FeatureCard
        hidden={isDashboard && !favorites.includes('social_media_reframe')}
        id="social_media_reframe"
        isFavorite={favorites.includes('social_media_reframe')}
        onToggleFavorite={() => toggleFavorite('social_media_reframe')}
        description="Reframes your timeline to 9:16 (Shorts/Reels), 4:5 (Feed), or 1:1 (Square)."
        title="Social Media Reframe"
        icon={<Smartphone size={18} />}
        category="output"
        helpText="Duplicates your current timeline and sets resolution to 9:16 (1080×1920), 4:5 (1080×1350), or 1:1 (1080×1080) with scale-to-crop."
      >
        <div className="flex flex-col gap-3">
          <ActionButton
            text="Convert to 9:16 (Shorts / Reels)"
            category="output"
            variant="primary"
            isLoading={loading['magic_reframe_916']}
            onClick={() => runTask('social_reframe', { format: '9:16' }, 'magic_reframe_916')}
          />
          <ActionButton
            text="Convert to 4:5 (Instagram / FB Feed)"
            category="output"
            variant="secondary"
            isLoading={loading['magic_reframe_45']}
            onClick={() => runTask('social_reframe', { format: '4:5' }, 'magic_reframe_45')}
          />
          <ActionButton
            text="Convert to 1:1 (Square)"
            category="output"
            variant="secondary"
            isLoading={loading['magic_reframe_11']}
            onClick={() => runTask('social_reframe', { format: '1:1' }, 'magic_reframe_11')}
          />
        </div>
      </FeatureCard>

      <FeatureCard
        hidden={isDashboard && !favorites.includes('quick_title')}
        id="quick_title"
        isFavorite={favorites.includes('quick_title')}
        onToggleFavorite={() => toggleFavorite('quick_title')}
        description="Drops a Text+ Fusion title at the playhead with your custom text, size, and color."
        title="Quick Title"
        icon={<Type size={18} />}
        category="magic"
        helpText="Inserts a Text+ Fusion title at the current playhead and applies your custom StyledText, Size, and RGB color directly to the TextPlus node."
      >
        <div className="tool-settings-layout">
          <div className="responsive-fields">
            <InputField
              id="quickTitleText"
              label="Title text"
              placeholder="Enter title text"
              value={titleText}
              onChange={setTitleText}
            />
            <InputField
              id="quickTitleSize"
              label="Font size (0.01–0.5)"
              type="number"
              min={0.01}
              max={0.5}
              step={0.01}
              placeholder="0.08"
              value={titleSize}
              onChange={setTitleSize}
            />
            <div className="form-field">
              <label htmlFor="quickTitleColor" className="block text-xs text-white/60 mb-2">
                Text color
              </label>
              <input
                id="quickTitleColor"
                aria-label="Text color"
                type="color"
                value={titleColor}
                onChange={(e) => setTitleColor(e.target.value)}
                className="h-[44px] w-full rounded-lg border border-white/10 bg-black/40 p-1 cursor-pointer"
              />
            </div>
          </div>
          <div className="tool-action-slot">
            <ActionButton
              text="Add Title at Playhead"
              category="magic"
              variant="primary"
              isLoading={loading['magic_title']}
              onClick={() => {
                const parsedSize = Number.parseFloat(titleSize)
                return runTask(
                  'add_title',
                  {
                    text: titleText.trim() || 'New Title',
                    ...(Number.isFinite(parsedSize) && parsedSize >= 0.01 && parsedSize <= 0.5
                      ? { font_size: parsedSize }
                      : {}),
                    color: /^#[0-9a-fA-F]{6}$/.test(titleColor) ? titleColor : '#ffffff',
                  },
                  'magic_title'
                )
              }}
            />
          </div>
        </div>
      </FeatureCard>

      <FeatureCard
        hidden={isDashboard && !favorites.includes('adjustment_layer')}
        id="adjustment_layer"
        isFavorite={favorites.includes('adjustment_layer')}
        onToggleFavorite={() => toggleFavorite('adjustment_layer')}
        description="Drops an Adjustment Clip on your chosen video track at the playhead."
        title="Quick Adjustment Layer"
        icon={<Combine size={18} />}
        category="magic"
        helpText="Adds an Adjustment Clip from your Media Pool onto the chosen video track at the current playhead without shifting clips."
      >
        <div className="tool-settings-layout">
          <div className="responsive-fields">
            <InputField
              id="adjTrackIndex"
              label="Target video track (1–20)"
              type="number"
              min={1}
              max={20}
              placeholder="5"
              value={adjTrack}
              onChange={setAdjTrack}
            />
            <InputField
              id="adjDurationSec"
              label="Duration (seconds)"
              type="number"
              min={0.5}
              max={600}
              step={0.5}
              placeholder="5"
              value={adjDuration}
              onChange={setAdjDuration}
            />
          </div>
          <div className="tool-action-slot">
            <ActionButton
              text="Add Adjustment Layer"
              category="magic"
              variant="primary"
              isLoading={loading['magic_adj']}
              disabled={!context.current_timeline}
              title={!context.current_timeline ? 'Requires an active timeline' : undefined}
              onClick={() =>
                runTask(
                  'add_adjustment_layer',
                  {
                    track_index: Math.min(20, Math.max(1, Number.parseInt(adjTrack, 10) || 5)),
                    duration_seconds: Math.min(600, Math.max(0.5, Number.parseFloat(adjDuration) || 5)),
                  },
                  'magic_adj'
                )
              }
            />
          </div>
        </div>
      </FeatureCard>

      <FeatureCard
        hidden={isDashboard && !favorites.includes('multicam_auto_sync')}
        id="multicam_auto_sync"
        isFavorite={favorites.includes('multicam_auto_sync')}
        onToggleFavorite={() => toggleFavorite('multicam_auto_sync')}
        description="Syncs the clips you've selected using their audio waveforms."
        title="Multi-Cam Auto Sync"
        icon={<Link size={18} />}
        category="organize"
        helpText="Select at least one video and one audio clip in the Media Pool, then click this to auto-sync them by waveform."
      >
        <ActionButton
          text="Sync Selected Clips"
          category="organize"
          variant="primary"
          isLoading={loading['magic_sync']}
          onClick={() => runTask('auto_sync', {}, 'magic_sync')}
        />
      </FeatureCard>

      <FeatureCard
        hidden={isDashboard && !favorites.includes('badwords')}
        id="badwords"
        isFavorite={favorites.includes('badwords')}
        onToggleFavorite={() => toggleFavorite('badwords')}
        description="Scans your timeline markers across all 16 Resolve colors and removes flagged ranges."
        warning="Creates a new timeline and preserves the source."
        className="md:col-span-2 ring-1 ring-brand-primary/30 shadow-xl shadow-brand-primary/20"
        title="BadWords Cleaner"
        icon={<Wand2 size={18} />}
        category="destructive"
        helpText="Scans color markers from the current timeline across all 16 Resolve marker colors. Choose which marker colors to remove, then create a clean timeline."
      >
        <div className="flex flex-col gap-4">
          <div className="flex items-center gap-3">
            <div className="tool-action-slot">
              <ActionButton
                text="Scan Markers"
                category="destructive"
                variant="secondary"
                isLoading={loading['bw_scan']}
                onClick={async () => {
                  setLoading((prev) => ({ ...prev, bw_scan: true }))
                  try {
                    const res = await fetch(`${API_BASE}/badwords/scan`)
                    const data: BadWordsScanResponse = await res.json()
                    setBwScan(data)
                    if (data.success) {
                      const nextColors: Record<string, boolean> = {}
                      Object.keys(data.summary || {}).forEach((color) => {
                        nextColors[color] = true
                      })
                      setBwColors((prev) => ({ ...prev, ...nextColors }))
                      addLog(`Found ${data.total_markers} markers on '${data.timeline_name}'`, 'success')
                    } else {
                      addLog(data.message, 'error')
                    }
                  } catch {
                    addLog('Failed to scan markers', 'error')
                  } finally {
                    setLoading((prev) => ({ ...prev, bw_scan: false }))
                  }
                }}
              />
            </div>
            {bwScan?.success && (
              <p className="text-xs text-white/50">
                Found <strong className="text-white/80">{bwScan.total_markers}</strong> markers ·
                <strong className="text-white/80"> {bwScan.total_marked_seconds}s</strong> marked
              </p>
            )}
          </div>

          {bwScan?.success && (
            <div className="space-y-3">
              <div className="flex flex-wrap gap-2">
                {Object.entries(bwScan.summary).map(([color, data]) => (
                  <span
                    key={color}
                    className={`px-3 py-1.5 rounded-lg border text-xs font-medium ${
                      MARKER_BADGE_STYLES[color] || 'bg-white/10 border-white/20 text-white/70'
                    }`}
                  >
                    {color}: {data.count} ({data.total_seconds}s)
                  </span>
                ))}
              </div>

              <div className="flex flex-wrap gap-4 px-1">
                {detectedColors.map((color) => (
                  <label
                    key={color}
                    className="flex items-center gap-2 cursor-pointer text-white/70 hover:text-white transition-colors text-xs"
                  >
                    <input
                      type="checkbox"
                      checked={Boolean(bwColors[color])}
                      onChange={(e) => setBwColors((prev) => ({ ...prev, [color]: e.target.checked }))}
                      className="w-3.5 h-3.5 accent-orange-500"
                    />
                    Remove {color}
                  </label>
                ))}
              </div>

              <div className="tool-action-slot">
                <ActionButton
                  text="Clean Timeline"
                  category="destructive"
                  variant="primary"
                  isLoading={loading['bw_clean']}
                  onClick={() => {
                    const selectedColors = detectedColors.filter((color) => bwColors[color])
                    if (selectedColors.length === 0) {
                      addLog('No colors selected for removal', 'error')
                      return
                    }
                    return runTask('badwords/clean', { colors: selectedColors }, 'bw_clean')
                  }}
                />
              </div>
            </div>
          )}
        </div>
      </FeatureCard>
    </div>
  )
}

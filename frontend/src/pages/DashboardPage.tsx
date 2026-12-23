import { BarChart3, Pin, ArrowUpRight, Sparkles } from 'lucide-react'
import { ActionButton } from '../components/ui'
import type { ProjectStatsResponse } from '../types/api'

const TOOL_CATALOG: Record<string, { label: string; tab: string; category: string }> = {
  create_master_folder: { label: 'Master Folder Setup', tab: 'master_ingest', category: 'Master Ingest' },
  master_ingest: { label: 'Auto Ingest', tab: 'master_ingest', category: 'Master Ingest' },
  snapshot: { label: 'Timeline Snapshot', tab: 'magic', category: 'Magic Tools' },
  magic_bin_organizer: { label: 'Magic Bin Organizer', tab: 'magic', category: 'Magic Tools' },
  batch_clip_renamer: { label: 'Batch Clip Renamer', tab: 'magic', category: 'Magic Tools' },
  social_media_reframe: { label: 'Social Media Reframe', tab: 'magic', category: 'Magic Tools' },
  quick_title: { label: 'Quick Title', tab: 'magic', category: 'Magic Tools' },
  adjustment_layer: { label: 'Quick Adjustment Layer', tab: 'magic', category: 'Magic Tools' },
  multicam_auto_sync: { label: 'Multi-Cam Auto Sync', tab: 'magic', category: 'Magic Tools' },
  badwords: { label: 'BadWords Cleaner', tab: 'magic', category: 'Magic Tools' },
  timecode_cutter: { label: 'Timecode Cutter', tab: 'cut', category: 'Cut & Trim' },
  clip_picker: { label: 'Clip Picker', tab: 'cut', category: 'Cut & Trim' },
  markers_to_timeline: { label: 'Markers to Timeline', tab: 'cut', category: 'Cut & Trim' },
  flag_filter: { label: 'Flag Filter', tab: 'cut', category: 'Cut & Trim' },
  merge_timelines: { label: 'Merge Timelines', tab: 'process', category: 'Process' },
  watermark_track: { label: 'Watermark Track', tab: 'process', category: 'Process' },
  auto_jcut__lcut: { label: 'Auto J-Cut / L-Cut', tab: 'process', category: 'Process' },
  silence_remover: { label: 'Silence Remover', tab: 'process', category: 'Process' },
  multiplatform_render: { label: 'Batch Timeline Render', tab: 'export', category: 'Export' },
  extract_thumbnails: { label: 'Extract Thumbnails', tab: 'export', category: 'Export' },
  auto_youtube_chapters: { label: 'Auto YouTube Chapters', tab: 'export', category: 'Export' },
  shotlist_generator: { label: 'Client Shotlist Exporter', tab: 'export', category: 'Export' },
}

interface Props {
  API_BASE: string
  favorites: string[]
  setFavorites: (v: string[]) => void
  loading: Record<string, boolean>
  setLoading: React.Dispatch<React.SetStateAction<Record<string, boolean>>>
  projectStats: ProjectStatsResponse | null
  setProjectStats: (v: ProjectStatsResponse) => void
  onNavigate: (tab: string, toolId?: string) => void
  addLog: (msg: string, type: 'info' | 'success' | 'error') => void
}

export function DashboardPage({
  API_BASE,
  favorites,
  setFavorites,
  loading,
  setLoading,
  projectStats,
  setProjectStats,
  onNavigate,
  addLog,
}: Props) {
  const pinnedTools = favorites.filter((id) => id in TOOL_CATALOG)

  return (
    <div className="page-stack">
      <div className="section-heading dashboard-heading">
        <div>
          <h1>Your workspace</h1>
          <p>Live Resolve project stats and quick access to your pinned tools.</p>
        </div>
        {pinnedTools.length > 0 && (
          <button type="button" className="secondary-button" onClick={() => setFavorites([])}>
            Reset pins
          </button>
        )}
      </div>

      <div className="bg-black/20 backdrop-blur-3xl border border-white/5 rounded-[20px] p-6 shadow-2xl">
        <h3 className="text-sm font-semibold mb-4 text-white/80 uppercase tracking-wider flex items-center gap-2">
          <BarChart3 size={16} className="text-brand-primary" /> Project Stats Dashboard
        </h3>
        <div className="mb-4">
          <ActionButton
            text="Refresh Stats"
            category="neutral"
            variant="secondary"
            isLoading={loading['proj_stats']}
            onClick={async () => {
              setLoading((prev) => ({ ...prev, proj_stats: true }))
              try {
                const res = await fetch(`${API_BASE}/project_stats`)
                const data = await res.json()
                setProjectStats(data)
                if (data.success) addLog(`Loaded stats for ${data.project_name}`, 'success')
                else addLog(data.message || 'Could not load project stats', 'error')
              } catch {
                addLog('Failed to get project stats', 'error')
              } finally {
                setLoading((prev) => ({ ...prev, proj_stats: false }))
              }
            }}
          />
        </div>
        {projectStats?.success ? (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-black/40 p-4 rounded-xl border border-white/5">
              <p className="text-[10px] text-white/40 uppercase tracking-widest mb-1">Total Timelines</p>
              <p className="text-2xl font-semibold text-white/90">{projectStats.timeline_count}</p>
            </div>
            <div className="bg-black/40 p-4 rounded-xl border border-white/5">
              <p className="text-[10px] text-white/40 uppercase tracking-widest mb-1">Total Duration</p>
              <p className="text-2xl font-semibold text-white/90">{projectStats.total_duration_seconds}s</p>
            </div>
            <div className="bg-black/40 p-4 rounded-xl border border-white/5">
              <p className="text-[10px] text-white/40 uppercase tracking-widest mb-1">Used Clips</p>
              <p className="text-2xl font-semibold text-white/90">{projectStats.total_clips_used}</p>
            </div>
            <div className="bg-black/40 p-4 rounded-xl border border-white/5">
              <p className="text-[10px] text-white/40 uppercase tracking-widest mb-1">Media Pool Files</p>
              <p className="text-2xl font-semibold text-white/90">{projectStats.total_pool_clips}</p>
            </div>
          </div>
        ) : (
          <p className="text-xs text-white/30 italic">Click refresh to load project statistics.</p>
        )}
      </div>

      <section className="panel">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-white/80 uppercase tracking-wider flex items-center gap-2">
            <Pin size={15} className="text-brand-primary" /> Pinned Tools
          </h3>
          <span className="text-xs text-white/40">Press Cmd/Ctrl + K for Command Palette</span>
        </div>

        {pinnedTools.length > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {pinnedTools.map((id) => {
              const meta = TOOL_CATALOG[id]
              return (
                <button
                  type="button"
                  key={id}
                  onClick={() => onNavigate(meta.tab, id)}
                  className="package-card text-left flex items-center justify-between gap-3"
                >
                  <div>
                    <div className="text-xs text-white/45 mb-1">{meta.category}</div>
                    <h3 className="text-sm font-medium text-white/90">{meta.label}</h3>
                  </div>
                  <ArrowUpRight size={16} className="text-brand-primary shrink-0" />
                </button>
              )
            })}
          </div>
        ) : (
          <div className="empty-state">
            <Sparkles size={24} />
            <h3>No pinned tools yet</h3>
            <p>
              Open any section and click the pin icon on your favorite tools to launch them from here in one click.
            </p>
          </div>
        )}
      </section>
    </div>
  )
}

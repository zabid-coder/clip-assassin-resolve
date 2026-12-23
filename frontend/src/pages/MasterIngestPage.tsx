import { useCallback, useEffect, useState } from 'react'
import {
  FolderTree,
  FolderPlus,
  Plus,
  Pencil,
  Copy,
  MoreHorizontal,
  ScanSearch,
  Film,
  Music,
  Mic,
  Sparkles,
  Image as ImageIcon,
  Volume2,
  CheckCircle2,
} from 'lucide-react'
import { ActionButton, FeatureCard, InputField } from '../components/ui'
import { FolderPresetBuilder, type FolderPreset } from '../components/workflow/FolderPresetBuilder'
import { usePersistedState } from '../hooks/usePersistedState'
import { api } from '../api'
import type { AppContext } from '../types/api'

const CLIP_COLORS = ['Orange', 'Teal', 'Purple', 'Lime', 'Blue', 'Yellow', 'Pink', 'Apricot']

const COLOR_DOTS: Record<string, string> = {
  Orange: '#f97316',
  Teal: '#14b8a6',
  Purple: '#a855f7',
  Lime: '#84cc16',
  Blue: '#3b82f6',
  Yellow: '#eab308',
  Pink: '#ec4899',
  Apricot: '#fb923c',
}

interface ScannedGroup {
  id: string
  folder: string
  timeline: string
  file_count: number
  total_bytes: number
  suggested_color: string
}

interface GroupConfig {
  id: string
  folder: string
  file_count: number
  total_bytes: number
  enabled: boolean
  timeline: string
  create_timeline: boolean
  color: string
}

interface AssetBucket {
  count: number
  bytes: number
}

interface ScanResult {
  root: string
  fingerprint: string
  file_count: number
  audio_count: number
  total_bytes: number
  active_project: string
  groups: ScannedGroup[]
  assets: {
    bg_music: AssetBucket
    voiceover: AssetBucket
    sfx: AssetBucket
    logos: AssetBucket
    stills: AssetBucket
    nested_audio: AssetBucket
  }
}

interface Props {
  isDashboard: boolean
  favorites: string[]
  toggleFavorite: (id: string) => void
  loading: Record<string, boolean>
  context?: AppContext
  addLog: (msg: string, type: 'info' | 'success' | 'error') => void
  runTask: (endpoint: string, payload: Record<string, unknown>, buttonId: string) => unknown
}

function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return '0 B'
  if (bytes >= 1024 ** 3) return `${(bytes / 1024 ** 3).toFixed(2)} GB`
  if (bytes >= 1024 ** 2) return `${(bytes / 1024 ** 2).toFixed(1)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${bytes} B`
}

export function MasterIngestPage({
  isDashboard,
  favorites,
  toggleFavorite,
  loading,
  context,
  addLog,
  runTask,
}: Props) {
  // --- Folder Setup State ---
  const [presets, setPresets] = useState<FolderPreset[]>([])
  const [selected, setSelected] = usePersistedState('folderPresetId', 'studio-master-v1')
  const [parentFolder, setParentFolder] = usePersistedState('createParentFolderInput', '')
  const [masterFolder, setMasterFolder] = usePersistedState('masterFolderInput', '')
  const [values, setValues] = useState<Record<string, string>>({})
  const [preview, setPreview] = useState('')
  const [builder, setBuilder] = useState<FolderPreset | null | undefined>(undefined)
  const [error, setError] = useState('')

  // --- Pro Auto Ingest Planner State ---
  const [targetMode, setTargetMode] = usePersistedState('ingestTargetMode', 'new_project')
  const [fps, setFps] = usePersistedState('ingestFps', '')
  const [resolution, setResolution] = usePersistedState('ingestResolution', 'match')
  const [separateStills, setSeparateStills] = useState(true)
  const [autoColorClips, setAutoColorClips] = useState(true)
  const [createMainEdit, setCreateMainEdit] = useState(false)
  const [scanning, setScanning] = useState(false)
  const [scanError, setScanError] = useState('')
  const [scanResult, setScanResult] = useState<ScanResult | null>(null)
  const [groupConfigs, setGroupConfigs] = useState<GroupConfig[]>([])
  const [includeAssets, setIncludeAssets] = useState<Record<string, boolean>>({
    bg_music: true,
    voiceover: true,
    sfx: true,
    logos: true,
    stills: true,
    nested_audio: true,
  })

  const refresh = useCallback(async () => {
    try {
      const data = await api('templates')
      setPresets(data.templates)
      if (!data.templates.some((p: FolderPreset) => p.id === selected)) {
        setSelected(data.templates[0]?.id || '')
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not load presets')
    }
  }, [selected, setSelected])

  const scanFolder = useCallback(
    async (folderPath: string, sepStills = separateStills) => {
      const trimmed = folderPath.trim()
      if (!trimmed) {
        setScanError('Choose a project footage folder first.')
        return
      }
      setScanning(true)
      setScanError('')
      try {
        const data = await api<ScanResult & { success: boolean }>('ingest/scan', {
          master_folder_path: trimmed,
          separate_stills: sepStills,
        })
        setScanResult(data)
        setGroupConfigs(
          data.groups.map((g) => ({
            id: g.id,
            folder: g.folder,
            file_count: g.file_count,
            total_bytes: g.total_bytes,
            enabled: true,
            timeline: g.timeline,
            create_timeline: true,
            color: g.suggested_color || 'Orange',
          }))
        )
      } catch (e) {
        setScanResult(null)
        setGroupConfigs([])
        setScanError(e instanceof Error ? e.message : 'Could not scan footage folder')
      } finally {
        setScanning(false)
      }
    },
    [separateStills]
  )

  useEffect(() => {
    void refresh()
    const listener = (event: Event) => {
      const target = (event as CustomEvent<string>).detail
      if (target) {
        setMasterFolder(target)
        setScanResult(null)
        setGroupConfigs([])
      }
    }
    window.addEventListener('folder-generated', listener)
    return () => window.removeEventListener('folder-generated', listener)
  }, [refresh, setMasterFolder])

  const active = presets.find((p) => p.id === selected)

  useEffect(() => {
    if (!active) return
    const next: Record<string, string> = {
      project: '',
      client: '',
      date: new Date().toLocaleDateString('en-CA'),
      operator: '',
    }
    active.parameters.forEach((p) => {
      next[p.name] = p.default ?? ''
    })
    setValues(next)
    setPreview('')
  }, [active])

  // Live debounced auto-preview whenever project name & parameters change
  useEffect(() => {
    if (!active || !values.project?.trim()) return
    const timer = setTimeout(() => {
      void api('templates/preview', { template_id: selected, parameters: values })
        .then((data) => {
          if (data.preview_tree) setPreview(data.preview_tree)
        })
        .catch(() => {})
    }, 260)
    return () => clearTimeout(timer)
  }, [active, selected, values])

  const act = async (fn: () => Promise<void>) => {
    setError('')
    try {
      await fn()
      return true
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Operation failed')
      return false
    }
  }

  const update = (name: string, value: string) => {
    setValues((prev) => ({ ...prev, [name]: value }))
  }

  const updateGroup = (id: string, patch: Partial<GroupConfig>) => {
    setGroupConfigs((prev) => prev.map((g) => (g.id === id ? { ...g, ...patch } : g)))
  }

  const activeProjectName = context?.project || scanResult?.active_project || ''

  const assetMeta: Array<{ key: keyof ScanResult['assets']; label: string; icon: typeof Music }> = [
    { key: 'bg_music', label: 'BG Music', icon: Music },
    { key: 'voiceover', label: 'Voiceover', icon: Mic },
    { key: 'sfx', label: 'SFX', icon: Volume2 },
    { key: 'logos', label: 'Logos & Graphics', icon: Sparkles },
    { key: 'stills', label: 'Stills & Photos', icon: ImageIcon },
    { key: 'nested_audio', label: 'Recorder Audio', icon: Film },
  ]

  return (
    <div className="page-stack">
      <FeatureCard
        hidden={isDashboard && !favorites.includes('create_master_folder')}
        id="create_master_folder"
        title="Master Folder Setup"
        icon={<FolderTree size={20} />}
        description="Studio Master 11-folder default preset with live preview and safe incremental Day/Camera expansion."
        helpText="1. Select Studio Master Production (or any custom preset). 2. Enter project details and Raw Footages layout (Cards, Multi-Camera, or Days + Cameras). 3. The live tree updates automatically. Existing files are never overwritten."
        isFavorite={favorites.includes('create_master_folder')}
        onToggleFavorite={() => toggleFavorite('create_master_folder')}
      >
        <div className="preset-toolbar">
          <select aria-label="Folder Template Preset" value={selected} onChange={(e) => setSelected(e.target.value)}>
            {presets.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
                {p.id.startsWith('custom-') ? ' · My preset' : ''}
              </option>
            ))}
          </select>
          <button type="button" className="secondary-button" onClick={() => setBuilder(null)}>
            <Plus size={14} />
            New Preset
          </button>
          <details className="preset-menu">
            <summary aria-label="Preset actions">
              <MoreHorizontal size={20} />
            </summary>
            <div className="preset-menu-items">
              <button
                type="button"
                disabled={!active}
                onClick={() =>
                  setBuilder(
                    active && !active.id.startsWith('custom-')
                      ? { ...structuredClone(active), id: '', name: `${active.name} (Custom)` }
                      : active
                  )
                }
              >
                <Pencil size={14} />
                {active && !active.id.startsWith('custom-') ? 'Customize copy' : 'Edit'}
              </button>
              <button
                type="button"
                disabled={!active}
                onClick={() =>
                  setBuilder(active ? { ...structuredClone(active), id: '', name: `${active.name} copy` } : null)
                }
              >
                <Copy size={14} />
                Duplicate
              </button>
              {selected.startsWith('custom-') && (
                <ActionButton
                  text="Delete preset"
                  variant="secondary"
                  requiresConfirm
                  onClick={() =>
                    act(async () => {
                      await api(`templates/${selected}`, undefined, 'DELETE')
                      await refresh()
                      addLog('Custom preset deleted', 'info')
                    })
                  }
                />
              )}
            </div>
          </details>
        </div>

        <div className="form-grid">
          {active &&
            [
              ...Object.entries(active.builtin_params || {}).map(([name, p]) => ({
                name,
                label: p.label,
                type: p.type,
                required: p.required,
                options: null as string[] | null,
              })),
              ...active.parameters,
            ].map((param) => (
              <label key={param.name} className="field-label">
                {param.label}
                {param.required ? ' *' : ''}
                {param.type === 'select' ? (
                  <select value={values[param.name] || ''} onChange={(e) => update(param.name, e.target.value)}>
                    {param.options?.map((option) => (
                      <option key={option} value={option}>
                        {option}
                      </option>
                    ))}
                  </select>
                ) : param.type === 'boolean' ? (
                  <select value={values[param.name] || 'false'} onChange={(e) => update(param.name, e.target.value)}>
                    <option value="false">No</option>
                    <option value="true">Yes</option>
                  </select>
                ) : (
                  <input
                    type={param.type === 'number' ? 'number' : param.type === 'date' ? 'date' : 'text'}
                    value={values[param.name] || ''}
                    onChange={(e) => update(param.name, e.target.value)}
                  />
                )}
              </label>
            ))}
        </div>

        <InputField
          id="createParentFolderInput"
          browseType="folder"
          placeholder="Parent directory for this project"
          value={parentFolder}
          onChange={setParentFolder}
        />

        <p className="text-xs text-white/45 flex items-center gap-1.5">
          <CheckCircle2 size={13} className="text-emerald-400 shrink-0" />
          Safe for existing projects: adding new shoot days or camera cards preserves all existing files.
        </p>

        {error && <p className="error-note">{error}</p>}
        {preview && (
          <pre className="folder-preview" aria-label="Expanded folder preview">
            {preview}
          </pre>
        )}

        <div className="action-row">
          <button
            type="button"
            className="secondary-button"
            disabled={!active}
            onClick={() =>
              act(async () => {
                const data = await api('templates/preview', { template_id: selected, parameters: values })
                setPreview(data.preview_tree)
              })
            }
          >
            Preview Structure
          </button>
          <button
            type="button"
            className="primary-button"
            disabled={!active}
            onClick={() =>
              runTask(
                'folder_generate',
                { template_id: selected, parameters: values, base_path: parentFolder.trim() },
                'create_master_folder'
              )
            }
          >
            Create folders
          </button>
        </div>
      </FeatureCard>

      {builder !== undefined && (
        <FolderPresetBuilder
          key={builder?.id || 'new'}
          initial={builder || undefined}
          onClose={() => setBuilder(undefined)}
          onSaved={(preset) => {
            setBuilder(undefined)
            void refresh().then(() => setSelected(preset.id))
            addLog('Folder preset saved and added to this menu', 'success')
          }}
        />
      )}

      <FeatureCard
        hidden={isDashboard && !favorites.includes('master_ingest')}
        id="master_ingest"
        title="Auto Ingest"
        icon={<FolderPlus size={20} />}
        description="Scan your project folder, customize timelines & smart bins, then ingest into a new or open Resolve project."
        helpText="1. Choose your project folder and click Scan Folder. 2. Choose New Project or Current Open Project (skips duplicate media paths). 3. Rename timelines, toggle Bin-Only, pick camera clip colors, and choose which Studio Asset bins (BG Music, Voiceover, SFX, Logo, Stills) to import."
        isFavorite={favorites.includes('master_ingest')}
        onToggleFavorite={() => toggleFavorite('master_ingest')}
      >
        <div className="tool-settings-layout">
          <div className="flex flex-col sm:flex-row gap-3 items-end">
            <div className="flex-1 w-full">
              <InputField
                id="masterFolderInput"
                browseType="folder"
                placeholder="Project footage folder"
                value={masterFolder}
                onChange={(val) => {
                  setMasterFolder(val)
                  setScanResult(null)
                }}
              />
            </div>
            <button
              type="button"
              onClick={() => void scanFolder(masterFolder)}
              disabled={scanning || !masterFolder.trim()}
              className="secondary-button flex items-center gap-2 shrink-0"
            >
              <ScanSearch size={15} />
              {scanning ? 'Scanning…' : 'Scan Folder'}
            </button>
          </div>

          <div className="responsive-fields">
            <label className="field-label">
              Target Resolve Project
              <select
                aria-label="Target Resolve Project"
                value={targetMode}
                onChange={(e) => setTargetMode(e.target.value)}
              >
                <option value="new_project">Create New Versioned Project</option>
                <option value="current_project">
                  Current Open Project{activeProjectName ? ` (${activeProjectName})` : ''} · Skip Duplicates
                </option>
              </select>
            </label>

            <label className="field-label">
              Timeline FPS
              <select aria-label="Timeline FPS" value={fps} onChange={(e) => setFps(e.target.value)}>
                <option value="">Match First Clip / Resolve Default</option>
                {['23.976', '24', '25', '29.97', '30', '50', '59.94', '60'].map((rate) => (
                  <option key={rate} value={rate}>
                    {rate} fps
                  </option>
                ))}
              </select>
            </label>

            <label className="field-label">
              Timeline Resolution
              <select
                aria-label="Timeline Resolution"
                value={resolution}
                onChange={(e) => setResolution(e.target.value)}
              >
                <option value="match">Match Source / Default</option>
                <option value="1920x1080">1920 × 1080 (Full HD)</option>
                <option value="3840x2160">3840 × 2160 (4K UHD)</option>
                <option value="1080x1920">1080 × 1920 (9:16 Vertical)</option>
                <option value="1080x1350">1080 × 1350 (4:5 Social Feed)</option>
              </select>
            </label>
          </div>

          <div className="flex flex-wrap gap-5 pt-1 text-xs text-white/75">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={separateStills}
                onChange={(e) => {
                  const next = e.target.checked
                  setSeparateStills(next)
                  if (scanResult && masterFolder.trim()) void scanFolder(masterFolder, next)
                }}
              />
              Route stills/photos to Stills &amp; Photos bin
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={autoColorClips}
                onChange={(e) => setAutoColorClips(e.target.checked)}
              />
              Auto-color clips by camera/group
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={createMainEdit}
                onChange={(e) => setCreateMainEdit(e.target.checked)}
              />
              Create empty 01_MAIN_EDIT timeline
            </label>
          </div>

          {scanError && <p className="error-note">{scanError}</p>}

          {scanResult && (
            <div className="space-y-4 pt-3 border-t border-white/10" aria-label="Interactive Ingest Plan">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-white/80">
                  Discovered Footage Groups ({groupConfigs.filter((g) => g.enabled).length}/{groupConfigs.length})
                </h4>
                <span className="text-xs text-white/45">
                  {scanResult.file_count} footage files · {formatBytes(scanResult.total_bytes)} total
                </span>
              </div>

              {groupConfigs.length > 0 ? (
                <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                  {groupConfigs.map((g) => (
                    <div
                      key={g.id}
                      className={`render-queue-row transition-opacity ${g.enabled ? '' : 'opacity-45'}`}
                    >
                      <div className="flex flex-wrap items-center gap-3">
                        <input
                          type="checkbox"
                          aria-label={`Include ${g.folder}`}
                          checked={g.enabled}
                          onChange={(e) => updateGroup(g.id, { enabled: e.target.checked })}
                        />
                        <div className="min-w-[140px] flex-1">
                          <div className="text-xs font-medium text-white/85 truncate">{g.folder}</div>
                          <div className="text-[11px] text-white/45">
                            {g.file_count} {g.file_count === 1 ? 'file' : 'files'} · {formatBytes(g.total_bytes)}
                          </div>
                        </div>

                        <input
                          aria-label={`Timeline name for ${g.folder}`}
                          value={g.timeline}
                          disabled={!g.enabled || !g.create_timeline}
                          onChange={(e) => updateGroup(g.id, { timeline: e.target.value })}
                          className="!min-h-[34px] !py-1 !px-2.5 flex-1 min-w-[180px]"
                        />

                        <label className="flex items-center gap-1.5 text-xs text-white/70 shrink-0 cursor-pointer">
                          <input
                            type="checkbox"
                            disabled={!g.enabled}
                            checked={g.create_timeline}
                            onChange={(e) => updateGroup(g.id, { create_timeline: e.target.checked })}
                          />
                          Timeline
                        </label>

                        {autoColorClips && (
                          <div className="flex items-center gap-1.5 shrink-0">
                            <span
                              className="w-2.5 h-2.5 rounded-full inline-block"
                              style={{ backgroundColor: COLOR_DOTS[g.color] || '#f97316' }}
                            />
                            <select
                              aria-label={`Clip color for ${g.folder}`}
                              value={g.color}
                              disabled={!g.enabled}
                              onChange={(e) => updateGroup(g.id, { color: e.target.value })}
                              className="!min-h-[34px] !py-1 !px-2 text-xs"
                            >
                              {CLIP_COLORS.map((c) => (
                                <option key={c} value={c}>
                                  {c}
                                </option>
                              ))}
                            </select>
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-white/45 italic">No raw footage groups found in this folder.</p>
              )}

              <div className="space-y-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-white/75">
                  Studio Asset Bins
                </h4>
                <div className="flex flex-wrap gap-2">
                  {assetMeta.map(({ key, label, icon: Icon }) => {
                    const bucket = scanResult.assets[key]
                    if (!bucket || bucket.count === 0) return null
                    return (
                      <label
                        key={key}
                        className={`flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs cursor-pointer transition-colors ${
                          includeAssets[key]
                            ? 'bg-brand-primary/15 border-brand-primary/35 text-white/90'
                            : 'bg-black/20 border-white/10 text-white/45'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={Boolean(includeAssets[key])}
                          onChange={(e) =>
                            setIncludeAssets((prev) => ({ ...prev, [key]: e.target.checked }))
                          }
                        />
                        <Icon size={13} />
                        <span>
                          {label} ({bucket.count}) · {formatBytes(bucket.bytes)}
                        </span>
                      </label>
                    )
                  })}
                  {assetMeta.every(({ key }) => !scanResult.assets[key]?.count) && (
                    <span className="text-xs text-white/40 italic">
                      No separate BG Music, Voiceover, SFX, Logo, or Stills detected.
                    </span>
                  )}
                </div>
              </div>
            </div>
          )}

          <div className="tool-action-slot">
            <ActionButton
              text="Review & Run Auto Ingest"
              isLoading={loading.master_ingest}
              onClick={() =>
                runTask(
                  'master_ingest',
                  {
                    master_folder_path: masterFolder.trim(),
                    target_mode: targetMode,
                    fps,
                    resolution,
                    separate_stills: separateStills,
                    auto_color_clips: autoColorClips,
                    create_main_edit: createMainEdit,
                    include_assets: includeAssets,
                    group_overrides: groupConfigs.map((g) => ({
                      id: g.id,
                      enabled: g.enabled,
                      timeline: g.timeline,
                      create_timeline: g.create_timeline,
                      color: g.color,
                    })),
                  },
                  'master_ingest'
                )
              }
            />
          </div>
        </div>
      </FeatureCard>
    </div>
  )
}

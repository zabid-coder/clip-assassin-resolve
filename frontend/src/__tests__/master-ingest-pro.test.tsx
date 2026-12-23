import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MasterIngestPage } from '../pages/MasterIngestPage'

describe('Master Ingest Pro UI', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('Interactive Auto Ingest Planner scans folder, edits timeline name, toggles target mode, and submits overrides', async () => {
    const runTask = vi.fn()
    vi.spyOn(globalThis, 'fetch').mockImplementation((input: RequestInfo | URL) => {
      const url = String(input)
      if (url.endsWith('/templates')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              success: true,
              templates: [
                {
                  id: 'studio-master-v1',
                  name: 'Studio Master Production (Default)',
                  description: '11-folder studio default',
                  structure: [],
                  parameters: [],
                  builtin_params: { project: { type: 'text', label: 'Project Name', required: true } },
                },
              ],
            })
          )
        )
      }
      if (url.endsWith('/ingest/scan')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              success: true,
              root: '/tmp/Shoot',
              fingerprint: 'fp123',
              file_count: 4,
              audio_count: 2,
              total_bytes: 52428800,
              active_project: 'Ongoing_Show',
              groups: [
                {
                  id: 'grp1',
                  folder: 'Raw Footages/FX3/Card 01',
                  timeline: 'FX3 · Card 01 Timeline',
                  file_count: 4,
                  total_bytes: 50000000,
                  suggested_color: 'Orange',
                },
              ],
              assets: {
                bg_music: { count: 1, bytes: 1000000 },
                voiceover: { count: 1, bytes: 1000000 },
                sfx: { count: 0, bytes: 0 },
                logos: { count: 2, bytes: 488000 },
                stills: { count: 0, bytes: 0 },
                nested_audio: { count: 0, bytes: 0 },
              },
            })
          )
        )
      }
      return Promise.resolve(new Response(JSON.stringify({ success: true, preview_tree: '📁 Demo' })))
    })

    render(
      <MasterIngestPage
        isDashboard={false}
        favorites={[]}
        toggleFavorite={() => {}}
        loading={{}}
        context={{ project: 'Ongoing_Show', timelines: ['Main'], current_timeline: 'Main' }}
        addLog={() => {}}
        runTask={runTask}
      />
    )

    fireEvent.change(screen.getByPlaceholderText(/project footage folder/i), {
      target: { value: '/tmp/Shoot' },
    })
    fireEvent.click(screen.getByRole('button', { name: /scan folder/i }))

    await waitFor(() => {
      expect(screen.getByDisplayValue('FX3 · Card 01 Timeline')).toBeInTheDocument()
      expect(screen.getByText(/Voiceover \(1\)/i)).toBeInTheDocument()
      expect(screen.getByText(/Logos & Graphics \(2\)/i)).toBeInTheDocument()
    })

    // Rename timeline and switch to Current Open Project mode + enable 01_MAIN_EDIT
    fireEvent.change(screen.getByDisplayValue('FX3 · Card 01 Timeline'), {
      target: { value: 'FX3 Selects' },
    })
    fireEvent.change(screen.getByLabelText(/target resolve project/i), {
      target: { value: 'current_project' },
    })
    fireEvent.click(screen.getByLabelText(/create empty 01_main_edit/i))
    fireEvent.click(screen.getByRole('button', { name: /review & run auto ingest/i }))

    expect(runTask).toHaveBeenCalledWith(
      'master_ingest',
      expect.objectContaining({
        master_folder_path: '/tmp/Shoot',
        target_mode: 'current_project',
        create_main_edit: true,
        group_overrides: [
          expect.objectContaining({ id: 'grp1', timeline: 'FX3 Selects', enabled: true, create_timeline: true }),
        ],
      }),
      'master_ingest'
    )
  })
})

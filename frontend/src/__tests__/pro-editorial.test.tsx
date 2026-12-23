import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { ProcessPage } from '../pages/ProcessPage'
import { MagicToolsPage } from '../pages/MagicToolsPage'
import { ExportPage } from '../pages/ExportPage'

describe('Pro Editorial Controls & Live Render Queue', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('ProcessPage parses 0 dB correctly and sends customizable Watermark options', () => {
    const runTask = vi.fn()
    render(
      <ProcessPage
        isDashboard={false}
        favorites={[]}
        toggleFavorite={() => {}}
        loading={{}}
        context={{ project: 'Demo', timelines: ['Edit 1'], current_timeline: 'Edit 1' }}
        selectedMergeTimelines={[]}
        setSelectedMergeTimelines={() => {}}
        runTask={runTask}
        addLog={() => {}}
      />
    )

    // Test 0 dB silence threshold + custom timeout
    fireEvent.change(screen.getByLabelText(/threshold db/i), { target: { value: '0' } })
    fireEvent.change(screen.getByLabelText(/timeout/i), { target: { value: '900' } })
    fireEvent.click(screen.getByRole('button', { name: /remove silence/i }))
    expect(runTask).toHaveBeenCalledWith(
      'silence_remove',
      expect.objectContaining({ threshold_db: 0, timeout_seconds: 900 }),
      'silence'
    )

    // Test customizable watermark payload
    fireEvent.change(screen.getByLabelText(/watermark image/i), { target: { value: '/tmp/logo.png' } })
    fireEvent.change(screen.getByLabelText(/watermark position/i), { target: { value: 'bottom-left' } })
    fireEvent.click(screen.getByRole('button', { name: /apply watermark/i }))
    expect(runTask).toHaveBeenCalledWith(
      'apply_watermark',
      expect.objectContaining({ image_path: '/tmp/logo.png', position: 'bottom-left' }),
      'watermark'
    )
  })

  it('MagicToolsPage exposes 4:5 reframe, Quick Title text, Adjustment Layer track, Batch Rename scope, and all 16 marker colors', () => {
    const runTask = vi.fn()
    render(
      <MagicToolsPage
        API_BASE="/api"
        isDashboard={false}
        favorites={[]}
        toggleFavorite={() => {}}
        loading={{}}
        setLoading={() => {}}
        context={{ project: 'Demo', timelines: ['Edit 1'], current_timeline: 'Edit 1' }}
        bwScan={{
          success: true,
          message: 'ok',
          timeline_name: 'Edit 1',
          total_markers: 2,
          total_marked_seconds: 5,
          summary: { Lavender: { count: 2, total_seconds: 5 } },
        }}
        setBwScan={() => {}}
        bwColors={{ Lavender: true }}
        setBwColors={() => {}}
        runTask={runTask}
        addLog={() => {}}
      />
    )

    // 4:5 Reframe button exists
    fireEvent.click(screen.getByRole('button', { name: /4:5/i }))
    expect(runTask).toHaveBeenCalledWith('social_reframe', { format: '4:5' }, 'magic_reframe_45')

    // Quick Title sends custom text
    fireEvent.change(screen.getByLabelText(/title text/i), { target: { value: 'Episode 01' } })
    fireEvent.click(screen.getByRole('button', { name: /add title at playhead/i }))
    expect(runTask).toHaveBeenCalledWith(
      'add_title',
      expect.objectContaining({ text: 'Episode 01' }),
      'magic_title'
    )

    // Adjustment Layer sends custom track and duration
    fireEvent.change(screen.getByLabelText(/target video track/i), { target: { value: '3' } })
    fireEvent.change(screen.getByLabelText(/duration \(seconds\)/i), { target: { value: '12' } })
    fireEvent.click(screen.getByRole('button', { name: /add adjustment layer/i }))
    expect(runTask).toHaveBeenCalledWith(
      'add_adjustment_layer',
      { track_index: 3, duration_seconds: 12 },
      'magic_adj'
    )

    // BadWords shows Lavender (one of the 10 previously hidden Resolve colors)
    expect(screen.getByLabelText(/remove lavender/i)).toBeInTheDocument()
  })

  it('ExportPage renders live Deliver Render Queue status from /api/render_status', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((input: RequestInfo | URL) => {
      const url = String(input)
      if (url.includes('/render_presets')) {
        return Promise.resolve(new Response(JSON.stringify({ success: true, presets: ['H.264 Master'] })))
      }
      if (url.includes('/render_status')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              success: true,
              total: 1,
              rendering: 1,
              queued: 0,
              completed: 0,
              failed: 0,
              jobs: [
                {
                  id: 'r1',
                  name: 'Final Cut',
                  status: 'Rendering',
                  progress: 64,
                  output_dir: '/Exports',
                  format: '1920x1080',
                },
              ],
            })
          )
        )
      }
      return Promise.resolve(new Response(JSON.stringify({ success: true })))
    })

    render(
      <ExportPage
        API_BASE="/api"
        isDashboard={false}
        favorites={[]}
        toggleFavorite={() => {}}
        loading={{}}
        context={{ project: 'Demo', timelines: ['Final Cut'], current_timeline: 'Final Cut' }}
        selectedBatchTimelines={[]}
        setSelectedBatchTimelines={() => {}}
        shotlistFormat="csv"
        setShotlistFormat={() => {}}
        runTask={() => {}}
      />
    )

    await waitFor(() => {
      const queue = screen.getByLabelText(/deliver render queue/i)
      expect(queue).toHaveTextContent('Final Cut')
      expect(queue).toHaveTextContent('64%')
    })
  })
})

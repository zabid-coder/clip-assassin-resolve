import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { Header } from '../components/layout/Header'
import { InputField } from '../components/ui/InputField'
import { SettingsPage } from '../pages/SettingsPage'
import { ToolWorkspace, useToolWorkspace } from '../components/workflow/ToolWorkspace'
import { useEffect } from 'react'

function DummyTool({ id, title }: { id: string; title: string }) {
  const ws = useToolWorkspace()
  const register = ws?.register
  useEffect(() => register?.({ id, title, description: '', icon: null }), [register, id, title])
  if (ws && ws.active !== id) return null
  return <div data-testid={`panel-content-${id}`}>{title} active</div>
}

describe('Core UI v3.0', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('Header renders live timeline HUD with timecode, FPS, and clip count', () => {
    render(
      <Header
        status={{ connected: true, message: 'Connected' }}
        handleConnect={() => {}}
        context={{ project: 'Client Film', timelines: ['Main Edit'], current_timeline: 'Main Edit' }}
        handleSetTimeline={() => {}}
        stats={{ name: 'Main Edit', fps: '24', clips: 42, timecode: '01:02:15:10' }}
      />
    )
    expect(screen.getByText('01:02:15:10')).toBeInTheDocument()
    expect(screen.getByText(/24\s*fps/i)).toBeInTheDocument()
    expect(screen.getByText(/42\s*clips/i)).toBeInTheDocument()
  })

  it('InputField calls onChange when pywebview native browse returns a path', async () => {
    const onChange = vi.fn()
    ;(window as unknown as { pywebview?: unknown }).pywebview = {
      api: {
        browse: vi.fn().mockResolvedValue({ success: true, path: '/Users/editor/logo.png' }),
      },
    }

    render(
      <InputField
        id="wmPath"
        placeholder="Logo path"
        browseType="file"
        value=""
        onChange={onChange}
      />
    )

    fireEvent.click(screen.getByRole('button', { name: /browse/i }))
    await waitFor(() => {
      expect(onChange).toHaveBeenCalledWith('/Users/editor/logo.png')
    })
    delete (window as unknown as { pywebview?: unknown }).pywebview
  })

  it('SettingsPage Factory Reset requires confirmation before wiping localStorage', () => {
    localStorage.setItem('appTheme', 'Rose')
    render(
      <SettingsPage
        animationsEnabled={true}
        setAnimationsEnabled={() => {}}
        setFavorites={() => {}}
        setLogs={() => {}}
        applyTheme={() => {}}
        addLog={() => {}}
      />
    )

    const btn = screen.getByRole('button', { name: /factory reset app/i })
    fireEvent.click(btn)
    // First click must enter confirmation state, NOT wipe immediately
    expect(screen.getByRole('button', { name: /click again to confirm/i })).toBeInTheDocument()
    expect(localStorage.getItem('appTheme')).toBe('Rose')
  })

  it('ToolWorkspace activates requestedTool for Command Palette deep-linking', async () => {
    render(
      <ToolWorkspace enabled={true} title="Process" requestedTool="silence_remover">
        <DummyTool id="merge_timelines" title="Merge" />
        <DummyTool id="silence_remover" title="Silence" />
      </ToolWorkspace>
    )
    await waitFor(() => {
      expect(screen.getByTestId('panel-content-silence_remover')).toBeInTheDocument()
    })
  })
})

import { useEffect, useState } from 'react'
import { CheckCircle2, Circle, RefreshCw, Link, Mic, Video, Captions, Trash2 } from 'lucide-react'
import { api } from '../api'
import { FeatureCard, InputField } from '../components/ui'
import { usePersistedState } from '../hooks/usePersistedState'

interface Props {
  runTask: (endpoint: string, payload: Record<string, unknown>, buttonId: string) => unknown
  addLog: (msg: string, type: 'info' | 'success' | 'error') => void
}

export function ConnectionsPage({ runTask, addLog }: Props) {
  const [checks, setChecks] = useState<{ name: string; ready: boolean; detail: string; version?: string }[]>([])
  const [settings, setSettings] = useState<any>({})
  const [error, setError] = useState('')

  const [model, setModel] = useState('base')
  const [modelDirty, setModelDirty] = useState(false)
  const [openaiKeyInput, setOpenaiKeyInput] = useState('')

  const [provider, setProvider] = useState('local')
  const [cloud, setCloud] = useState(false)
  const [transcriptionLanguage, setTranscriptionLanguage] = usePersistedState('transcriptionLanguage', '')
  const [transcriptionMedia, setTranscriptionMedia] = usePersistedState('transcriptionMedia', '')
  const [transcriptionOutput, setTranscriptionOutput] = usePersistedState('transcriptionOutput', '')

  const [youtubeClientId, setYoutubeClientId] = useState('')
  const [youtubeClientSecret, setYoutubeClientSecret] = useState('')
  const [youtubeVideoPath, setYoutubeVideoPath] = usePersistedState('youtubeVideoPath', '')
  const [youtubeVideoTitle, setYoutubeVideoTitle] = usePersistedState('youtubeVideoTitle', '')
  const [youtubeVideoDesc, setYoutubeVideoDesc] = usePersistedState('youtubeVideoDescription', '')
  const [uploadConsent, setUploadConsent] = useState(false)
  const [privacy, setPrivacy] = useState('private')

  const refresh = async () => {
    try {
      const [capabilities, connections] = await Promise.all([api('capabilities'), api('integrations')])
      setChecks(capabilities.checks)
      setSettings(connections)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Connection check failed')
    }
  }

  useEffect(() => {
    void refresh()
    const timer = setInterval(() => {
      void api('integrations')
        .then(setSettings)
        .catch(() => {})
    }, 5000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    if (!modelDirty && settings.whisper_model) setModel(settings.whisper_model)
  }, [settings.whisper_model, modelDirty])

  const act = async (fn: () => Promise<void>) => {
    setError('')
    try {
      await fn()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Connection action failed')
    }
  }

  return (
    <div className="page-stack">
      <div className="section-heading">
        <div>
          <div className="eyebrow">Readiness &amp; providers</div>
          <h1>Connections</h1>
          <p>Check your tools, configure optional speech providers and connect a YouTube account.</p>
        </div>
        <button type="button" className="secondary-button" onClick={refresh}>
          <RefreshCw size={14} />
          Check again
        </button>
      </div>

      {error && <p className="error-note">{error}</p>}

      <section className="panel">
        <div className="eyebrow">Capability checks</div>
        {checks.map((check) => (
          <div className="font-row" key={check.name}>
            <span className="flex items-center gap-2">
              {check.ready ? <CheckCircle2 size={16} className="text-emerald-300" /> : <Circle size={16} />}
              <strong className="font-medium">{check.name}</strong>
              {check.version && <small>{check.version}</small>}
            </span>
            <span className="muted max-w-[55%] text-right">{check.detail}</span>
          </div>
        ))}
      </section>

      <FeatureCard
        id="native_subtitles"
        title="Resolve Subtitles"
        icon={<Captions size={20} />}
        description="Generate subtitles locally with Resolve Studio's speech tools."
        helpText="Select a timeline containing speech in Resolve. This uses Resolve's native transcription feature and does not require a cloud account."
      >
        <div className="action-row">
          <button
            type="button"
            className="primary-button"
            onClick={() => runTask('subtitles', {}, 'native_subtitles')}
          >
            Review subtitle generation
          </button>
        </div>
      </FeatureCard>

      <section className="panel page-stack">
        <div>
          <div className="eyebrow">Optional speech provider</div>
          <h2 className="text-lg">Transcription settings</h2>
          <p className="muted mt-2">
            Local Whisper stays on this device. OpenAI receives media only when you select the cloud provider and confirm a transcription.
          </p>
        </div>

        <div className="form-grid">
          <label className="field-label">
            Local Whisper model
            <select
              value={model}
              onChange={(e) => {
                setModel(e.target.value)
                setModelDirty(true)
              }}
            >
              {['tiny', 'base', 'small', 'medium', 'large'].map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </label>
          <label className="field-label">
            OpenAI API key
            <input
              type="password"
              autoComplete="off"
              value={openaiKeyInput}
              onChange={(e) => setOpenaiKeyInput(e.target.value)}
              placeholder={settings.openai_configured ? 'Saved securely · enter to replace' : 'Enter API key'}
            />
          </label>
        </div>

        <p className="muted">
          Cloud SDK: {!settings.success ? 'Checking…' : settings.openai_sdk ? 'Ready' : 'Not installed'} · Secure
          credential storage: {!settings.success ? 'Checking…' : settings.secure_storage ? 'Ready' : 'Not installed'} ·
          Local Whisper: {!settings.success ? 'Checking…' : settings.local_whisper ? 'Ready' : 'Not installed'}
        </p>

        <div className="action-row">
          <button
            type="button"
            className="primary-button"
            onClick={() =>
              act(async () => {
                const key = openaiKeyInput.trim()
                const data = await api('integrations', {
                  whisper_model: model,
                  ...(key ? { openai_key: key } : {}),
                })
                setOpenaiKeyInput('')
                setModelDirty(false)
                addLog(data.message, 'success')
                await refresh()
              })
            }
          >
            Save speech settings
          </button>
          {settings.openai_configured && (
            <button
              type="button"
              className="secondary-button flex items-center gap-1.5"
              onClick={() =>
                act(async () => {
                  const data = await api('integrations/openai/clear', {})
                  addLog(data.message, 'info')
                  await refresh()
                })
              }
            >
              <Trash2 size={14} />
              Remove OpenAI key
            </button>
          )}
        </div>

        <details>
          <summary className="text-xs cursor-pointer">Dependency setup</summary>
          <pre className="folder-preview !min-h-0 mt-3">
            {'python -m pip install -r requirements-integrations.txt\npython -m pip install openai-whisper'}
          </pre>
          <p className="muted mt-2">
            The local model downloads on first use. Models need disk space and suitable hardware.
          </p>
        </details>
      </section>

      <FeatureCard
        id="transcribe"
        title="Transcribe Media"
        icon={<Mic size={20} />}
        description="Save a text transcript and timestamped JSON from a selected audio/video file."
        helpText="Choose a provider, media file, language and output folder. Local Whisper may download its model on first use."
      >
        <div className="form-grid">
          <label className="field-label">
            Provider
            <select
              value={provider}
              onChange={(e) => {
                setProvider(e.target.value)
                setCloud(false)
              }}
            >
              <option value="local">Local Whisper</option>
              <option value="openai">OpenAI</option>
            </select>
          </label>
          <InputField
            id="transcriptionLanguage"
            placeholder="Language code, e.g. en or bn (optional)"
            value={transcriptionLanguage}
            onChange={setTranscriptionLanguage}
          />
        </div>
        <InputField
          id="transcriptionMedia"
          browseType="file"
          placeholder="Audio or video file to transcribe"
          value={transcriptionMedia}
          onChange={setTranscriptionMedia}
        />
        <InputField
          id="transcriptionOutput"
          browseType="folder"
          placeholder="Transcript output directory"
          value={transcriptionOutput}
          onChange={setTranscriptionOutput}
        />
        {provider === 'openai' && (
          <label className="flex gap-2 items-start">
            <input type="checkbox" checked={cloud} onChange={(e) => setCloud(e.target.checked)} />
            Send this selected file to OpenAI. API usage may incur charges.
          </label>
        )}
        <div className="action-row">
          <button
            type="button"
            className="primary-button"
            onClick={() =>
              runTask(
                'transcribe',
                {
                  provider,
                  audio_path: transcriptionMedia.trim(),
                  target_dir: transcriptionOutput.trim(),
                  language: transcriptionLanguage.trim(),
                  allow_cloud: cloud,
                },
                'transcribe'
              )
            }
          >
            Review transcription
          </button>
        </div>
      </FeatureCard>

      <section className="panel page-stack">
        <div>
          <div className="eyebrow">YouTube account</div>
          <h2 className="text-lg">Connect with Google</h2>
          <p className="muted mt-2">
            Use your Google Cloud Desktop OAuth client with YouTube Data API enabled. Sign-in opens in your system browser.
          </p>
        </div>
        <label className="field-label">
          Import Google Desktop client JSON
          <input
            type="file"
            accept=".json"
            onChange={(e) => {
              const file = e.target.files?.[0]
              if (file) {
                void act(async () => {
                  const data = JSON.parse(await file.text()).installed
                  if (!data?.client_id || !data?.client_secret) {
                    throw new Error('Choose a Google Desktop OAuth client JSON file')
                  }
                  setYoutubeClientId(data.client_id)
                  setYoutubeClientSecret(data.client_secret)
                  addLog('Client settings loaded. Choose Save client settings to keep them.', 'info')
                })
              }
            }}
          />
        </label>
        <a
          className="text-button"
          href="https://developers.google.com/youtube/v3/guides/auth/installed-apps"
          target="_blank"
          rel="noreferrer"
        >
          Google Desktop OAuth setup guide
        </a>
        <div className="form-grid">
          <label className="field-label">
            Desktop OAuth client ID
            <input
              value={youtubeClientId}
              onChange={(e) => setYoutubeClientId(e.target.value)}
              placeholder={settings.youtube_configured ? 'Client ID saved · enter to replace' : 'Google client ID'}
            />
          </label>
          <label className="field-label">
            Client secret
            <input
              type="password"
              autoComplete="off"
              value={youtubeClientSecret}
              onChange={(e) => setYoutubeClientSecret(e.target.value)}
              placeholder="Enter to save or replace"
            />
          </label>
        </div>
        <p className="muted">
          {settings.oauth?.message} {settings.youtube_connected ? 'Saved YouTube authorization is available.' : ''}
        </p>
        <div className="action-row">
          <button
            type="button"
            className="secondary-button"
            onClick={() =>
              act(async () => {
                const id = youtubeClientId.trim()
                const secret = youtubeClientSecret.trim()
                if (!id && !secret) throw new Error('Enter a client ID or client secret')
                await api('integrations', {
                  ...(id ? { youtube_client_id: id } : {}),
                  ...(secret ? { youtube_client_secret: secret } : {}),
                })
                setYoutubeClientSecret('')
                addLog('YouTube client settings saved', 'success')
                await refresh()
              })
            }
          >
            Save client settings
          </button>
          <button
            type="button"
            className="primary-button"
            disabled={settings.oauth?.state === 'connecting'}
            onClick={() =>
              act(async () => {
                const data = await api('integrations/youtube/connect', {})
                addLog(data.message, 'info')
                await refresh()
              })
            }
          >
            <Link size={14} />
            Connect YouTube
          </button>
          {settings.youtube_connected && (
            <button
              type="button"
              className="secondary-button"
              onClick={() =>
                act(async () => {
                  await api('integrations/youtube/disconnect', {})
                  await refresh()
                })
              }
            >
              Disconnect
            </button>
          )}
        </div>
      </section>

      <FeatureCard
        id="youtube_upload"
        title="Upload to YouTube"
        icon={<Video size={20} />}
        description="Upload a rendered video to the connected account."
        helpText="Select your finished video and review the title, description and visibility. Uploads use resumable chunks; cancellation stops before the next chunk."
      >
        <InputField
          id="youtubeVideoPath"
          browseType="file"
          placeholder="Rendered video file"
          value={youtubeVideoPath}
          onChange={setYoutubeVideoPath}
        />
        <InputField
          id="youtubeVideoTitle"
          placeholder="Video title"
          value={youtubeVideoTitle}
          onChange={setYoutubeVideoTitle}
        />
        <label className="field-label">
          Description
          <textarea
            rows={4}
            value={youtubeVideoDesc}
            onChange={(e) => setYoutubeVideoDesc(e.target.value)}
          />
        </label>
        <label className="field-label">
          Visibility
          <select value={privacy} onChange={(e) => setPrivacy(e.target.value)}>
            {['private', 'unlisted', 'public'].map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label className="flex gap-2 items-start">
          <input type="checkbox" checked={uploadConsent} onChange={(e) => setUploadConsent(e.target.checked)} />
          Upload this selected video to my connected YouTube account with {privacy} visibility.
        </label>
        <div className="action-row">
          <button
            type="button"
            className="primary-button"
            onClick={() =>
              runTask(
                'youtube_upload',
                {
                  video_path: youtubeVideoPath.trim(),
                  title: youtubeVideoTitle.trim(),
                  description: youtubeVideoDesc,
                  privacy,
                  allow_cloud: uploadConsent,
                },
                'youtube_upload'
              )
            }
          >
            Review upload
          </button>
        </div>
      </FeatureCard>
    </div>
  )
}

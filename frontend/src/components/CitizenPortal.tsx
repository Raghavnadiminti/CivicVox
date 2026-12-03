import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Room, RoomEvent } from 'livekit-client'
import {
  complaintsApi,
  type Complaint,
  type ComplaintCategory,
  type ComplaintStatus,
  type PreferredLanguage,
} from '../api'
import { CheckCircleIcon, CopyIcon, MicIcon, PhoneOffIcon, SearchIcon } from './Icons'

export type CitizenSection = 'register' | 'status' | 'voice'

const CATEGORIES: ComplaintCategory[] = [
  'Garbage collection',
  'Road damage',
  'Drainage',
  'Water supply',
  'Streetlights',
  'Public sanitation',
  'Other',
]

const LANGUAGES: PreferredLanguage[] = ['English', 'Telugu', 'Hindi', 'Telugu-English']

const PROGRESS_STEPS: ComplaintStatus[] = ['Registered', 'Assigned', 'In Progress', 'Resolved']

interface CitizenPortalProps {
  section: CitizenSection
  onSectionChange: (section: CitizenSection) => void
  onNotice: (notice: { type: 'success' | 'error'; text: string } | null) => void
}

export function CitizenPortal({ section, onSectionChange, onNotice }: CitizenPortalProps) {
  const [category, setCategory] = useState<ComplaintCategory>('Garbage collection')
  const [description, setDescription] = useState('')
  const [location, setLocation] = useState('')
  const [landmark, setLandmark] = useState('')
  const [citizenName, setCitizenName] = useState('')
  const [citizenPhone, setCitizenPhone] = useState('')
  const [language, setLanguage] = useState<PreferredLanguage>('English')
  const [submitting, setSubmitting] = useState(false)
  const [createdComplaint, setCreatedComplaint] = useState<Complaint | null>(null)
  const [copiedId, setCopiedId] = useState(false)

  const [statusId, setStatusId] = useState('')
  const [checkingStatus, setCheckingStatus] = useState(false)
  const [statusComplaint, setStatusComplaint] = useState<Complaint | null>(null)

  const [voiceConnecting, setVoiceConnecting] = useState(false)
  const [voiceConnected, setVoiceConnected] = useState(false)
  const [voiceMessage, setVoiceMessage] = useState('')
  const [voicePlaybackReady, setVoicePlaybackReady] = useState(false)
  const roomRef = useRef<Room | null>(null)
  const audioElementsRef = useRef<HTMLMediaElement[]>([])

  useEffect(() => {
    return () => {
      audioElementsRef.current.forEach((el) => el.remove())
      audioElementsRef.current = []
      void roomRef.current?.disconnect()
      roomRef.current = null
    }
  }, [])

  async function submitComplaint(event: FormEvent) {
    event.preventDefault()
    setSubmitting(true)
    onNotice(null)
    try {
      const complaint = await complaintsApi.create(
        {
          category,
          description,
          location,
          landmark,
          citizen_name: citizenName || undefined,
          citizen_phone: citizenPhone || undefined,
          preferred_language: language,
        },
        crypto.randomUUID(),
      )
      setCreatedComplaint(complaint)
      setCopiedId(false)
      onNotice({ type: 'success', text: `Complaint registered under ${complaint.complaint_id}.` })
      setDescription('')
      setLocation('')
      setLandmark('')
      setCitizenName('')
      setCitizenPhone('')
    } catch (error) {
      onNotice({ type: 'error', text: error instanceof Error ? error.message : 'Registration failed.' })
    } finally {
      setSubmitting(false)
    }
  }

  async function copyComplaintId(id: string) {
    try {
      await navigator.clipboard.writeText(id)
      setCopiedId(true)
      setTimeout(() => setCopiedId(false), 2000)
    } catch {
      setCopiedId(false)
    }
  }

  async function fetchStatus(id: string) {
    if (!id.trim()) return
    setCheckingStatus(true)
    setStatusComplaint(null)
    onNotice(null)
    try {
      setStatusComplaint(await complaintsApi.get(id))
    } catch (error) {
      onNotice({ type: 'error', text: error instanceof Error ? error.message : 'Complaint not found.' })
    } finally {
      setCheckingStatus(false)
    }
  }

  function trackCreatedComplaint(id: string) {
    setStatusId(id)
    onSectionChange('status')
    void fetchStatus(id)
  }

  async function checkStatus(event: FormEvent) {
    event.preventDefault()
    await fetchStatus(statusId)
  }

  async function connectVoice() {
    setVoiceConnecting(true)
    setVoiceMessage('Connecting to voice desk...')
    try {
      const credentials = await complaintsApi.livekitToken(
        `municipal-${crypto.randomUUID().slice(0, 8)}`,
        citizenName || 'Citizen',
      )
      const room = new Room({ adaptiveStream: true, dynacast: true })
      roomRef.current = room

      room.on(RoomEvent.Connected, () => {
        setVoiceConnected(true)
        setVoiceConnecting(false)
        setVoiceMessage('Call active. Speak when the assistant greets you.')
      })
      room.on(RoomEvent.Disconnected, () => {
        audioElementsRef.current.forEach((el) => el.remove())
        audioElementsRef.current = []
        setVoiceConnected(false)
        setVoiceConnecting(false)
        setVoicePlaybackReady(false)
        setVoiceMessage('Call ended.')
      })
      room.on(RoomEvent.TrackSubscribed, (track) => {
        if (track.kind === 'audio') {
          const element = track.attach()
          element.autoplay = true
          element.controls = false
          document.body.append(element)
          audioElementsRef.current.push(element)
          void element.play().catch(() => {
            setVoiceMessage('Audio ready. Click Enable audio below to hear the assistant.')
          })
        }
      })
      room.on(RoomEvent.AudioPlaybackStatusChanged, (playing) => {
        setVoicePlaybackReady(playing)
        if (playing) {
          setVoiceMessage('Call active and audio connected. You can speak now.')
        } else {
          setVoiceMessage('Connected. Click Enable audio to start playback.')
        }
      })

      await room.connect(credentials.url, credentials.token)
      await room.localParticipant.setMicrophoneEnabled(true)
      await room.startAudio()
    } catch (error) {
      setVoiceConnecting(false)
      setVoiceConnected(false)
      setVoiceMessage(error instanceof Error ? error.message : 'Could not connect to the voice desk.')
    }
  }

  async function enableVoiceAudio() {
    try {
      await roomRef.current?.startAudio()
      setVoicePlaybackReady(true)
      setVoiceMessage('Audio enabled. You can speak now.')
    } catch (error) {
      setVoiceMessage(error instanceof Error ? error.message : 'Could not enable audio.')
    }
  }

  async function disconnectVoice() {
    audioElementsRef.current.forEach((el) => el.remove())
    audioElementsRef.current = []
    await roomRef.current?.disconnect()
    roomRef.current = null
    setVoiceConnected(false)
  }

  const activeStepIndex = statusComplaint
    ? PROGRESS_STEPS.indexOf(statusComplaint.status)
    : -1

  if (section === 'register') {
    return (
      <section className="panel wide-panel">
        <div className="panel-header">
          <h1>Report a municipal issue</h1>
          <p>Provide location and problem details below. Name and phone are optional.</p>
        </div>

        {createdComplaint && (
          <div className="receipt-banner" role="status">
            <div className="receipt-info">
              <CheckCircleIcon className="receipt-icon" />
              <div>
                <strong>Registered: {createdComplaint.complaint_id}</strong>
                <p>Use this reference number to check status updates.</p>
              </div>
            </div>
            <div className="receipt-actions">
              <button type="button" className="secondary small-btn" onClick={() => void copyComplaintId(createdComplaint.complaint_id)}>
                <CopyIcon className="btn-icon" />
                <span>{copiedId ? 'Copied' : 'Copy ID'}</span>
              </button>
              <button type="button" className="primary small-btn" onClick={() => trackCreatedComplaint(createdComplaint.complaint_id)}>
                <span>View status</span>
              </button>
            </div>
          </div>
        )}

        <form className="complaint-form" onSubmit={submitComplaint}>
          <label>
            <span>Category</span>
            <select
              value={category}
              onChange={(event) => setCategory(event.target.value as ComplaintCategory)}
            >
              {CATEGORIES.map((item) => (
                <option key={item} value={item}>{item}</option>
              ))}
            </select>
          </label>

          <label>
            <span>Preferred language</span>
            <select
              value={language}
              onChange={(event) => setLanguage(event.target.value as PreferredLanguage)}
            >
              {LANGUAGES.map((lang) => (
                <option key={lang} value={lang}>{lang}</option>
              ))}
            </select>
          </label>

          <label className="span-two">
            <div className="label-row">
              <span>Description</span>
              <span className="char-count">{description.length} / 2000</span>
            </div>
            <textarea
              required
              minLength={5}
              maxLength={2000}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Describe the issue clearly (e.g., overflowing bin, broken streetlight, water leak)"
            />
          </label>

          <label>
            <span>Location / street</span>
            <input
              required
              minLength={2}
              value={location}
              onChange={(event) => setLocation(event.target.value)}
              placeholder="Ward, street name, or area"
            />
          </label>

          <label>
            <span>Nearby landmark</span>
            <input
              required
              minLength={2}
              value={landmark}
              onChange={(event) => setLandmark(event.target.value)}
              placeholder="Example: Opposite City Bus Stop"
            />
          </label>

          <label>
            <div className="label-row">
              <span>Citizen name</span>
              <em>Optional</em>
            </div>
            <input
              value={citizenName}
              onChange={(event) => setCitizenName(event.target.value)}
              placeholder="Full name"
            />
          </label>

          <label>
            <div className="label-row">
              <span>Citizen phone</span>
              <em>Optional</em>
            </div>
            <input
              value={citizenPhone}
              onChange={(event) => setCitizenPhone(event.target.value)}
              placeholder="+91 98765 43210"
            />
          </label>

          <div className="form-footer span-two">
            <p className="form-hint">Duplicate submissions within a short window are automatically blocked.</p>
            <button className="primary submit-btn" type="submit" disabled={submitting}>
              {submitting ? 'Submitting...' : 'Submit complaint'}
            </button>
          </div>
        </form>
      </section>
    )
  }

  if (section === 'status') {
    return (
      <section className="panel narrow-panel">
        <div className="panel-header">
          <h1>Check complaint status</h1>
          <p>Enter your municipal reference ID to see current progress.</p>
        </div>

        <form className="status-form" onSubmit={checkStatus}>
          <div className="search-field">
            <SearchIcon className="search-icon" />
            <input
              required
              value={statusId}
              onChange={(event) => setStatusId(event.target.value)}
              placeholder="MUN-2026-000001"
            />
          </div>
          <button className="primary" type="submit" disabled={checkingStatus}>
            {checkingStatus ? 'Looking up...' : 'Look up'}
          </button>
        </form>

        {statusComplaint && (
          <article className="status-card">
            <div className="status-card-top">
              <div>
                <span className="status-id-label">Reference ID</span>
                <h2>{statusComplaint.complaint_id}</h2>
              </div>
              <span className={`status-badge status-${statusComplaint.status.toLowerCase().replaceAll(' ', '-')}`}>
                {statusComplaint.status}
              </span>
            </div>

            {statusComplaint.status !== 'Rejected' ? (
              <div className="progress-track" aria-label="Resolution progress">
                {PROGRESS_STEPS.map((step, index) => {
                  const completed = activeStepIndex >= index
                  return (
                    <div key={step} className={`progress-step ${completed ? 'done' : ''}`}>
                      <span className="step-dot" />
                      <span className="step-label">{step}</span>
                    </div>
                  )
                })}
              </div>
            ) : (
              <div className="rejected-banner">
                This complaint was marked as Rejected. Contact the municipal office for details.
              </div>
            )}

            <dl className="status-details">
              <div><dt>Category</dt><dd>{statusComplaint.category}</dd></div>
              <div><dt>Location</dt><dd>{statusComplaint.location}</dd></div>
              <div><dt>Landmark</dt><dd>{statusComplaint.landmark}</dd></div>
              <div><dt>Language</dt><dd>{statusComplaint.preferred_language}</dd></div>
              <div><dt>Registered</dt><dd>{new Date(statusComplaint.created_at).toLocaleString()}</dd></div>
              <div><dt>Last updated</dt><dd>{new Date(statusComplaint.updated_at).toLocaleString()}</dd></div>
            </dl>

            <div className="status-description">
              <span className="desc-title">Description</span>
              <p>{statusComplaint.description}</p>
            </div>
          </article>
        )}
      </section>
    )
  }

  return (
    <section className="panel narrow-panel voice-panel">
      <div className="voice-header">
        <div className={`voice-badge ${voiceConnected ? 'live' : ''}`}>
          <span className="voice-dot" />
          <span>{voiceConnected ? 'Live call' : 'Ready'}</span>
        </div>
        <h1>Voice complaint desk</h1>
        <p>Speak directly with the municipal assistant to register an issue or check an existing complaint.</p>
      </div>

      <div className="voice-meta">
        <div>
          <span className="meta-label">Supported languages</span>
          <p className="meta-value">English, Telugu, Hindi, and Telugu-English</p>
        </div>
        <div>
          <span className="meta-label">Session status</span>
          <p className="meta-value">{voiceMessage || 'Microphone access will be requested when you start the call.'}</p>
        </div>
      </div>

      <div className="voice-controls">
        {voiceConnected ? (
          <>
            {!voicePlaybackReady && (
              <button className="primary" onClick={() => void enableVoiceAudio()}>
                Enable audio
              </button>
            )}
            <button className="danger" onClick={() => void disconnectVoice()}>
              <PhoneOffIcon className="btn-icon" />
              <span>End call</span>
            </button>
          </>
        ) : (
          <button className="primary" disabled={voiceConnecting} onClick={() => void connectVoice()}>
            <MicIcon className="btn-icon" />
            <span>{voiceConnecting ? 'Connecting...' : 'Start voice call'}</span>
          </button>
        )}
      </div>
    </section>
  )
}

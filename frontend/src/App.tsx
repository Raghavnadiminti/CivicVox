import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Room, RoomEvent } from 'livekit-client'
import './App.css'
import {
  complaintsApi,
  type Complaint,
  type ComplaintCategory,
  type ComplaintList,
  type ComplaintStatus,
  type PreferredLanguage,
} from './api'

const categories: ComplaintCategory[] = [
  'Garbage collection',
  'Road damage',
  'Drainage',
  'Water supply',
  'Streetlights',
  'Public sanitation',
  'Other',
]

const statuses: ComplaintStatus[] = ['Registered', 'Assigned', 'In Progress', 'Resolved', 'Rejected']

type Tab = 'register' | 'status' | 'complaints' | 'voice'

function App() {
  const [tab, setTab] = useState<Tab>('register')
  const [health, setHealth] = useState<'checking' | 'connected' | 'degraded'>('checking')
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null)

  const [category, setCategory] = useState<ComplaintCategory>('Garbage collection')
  const [description, setDescription] = useState('')
  const [location, setLocation] = useState('')
  const [landmark, setLandmark] = useState('')
  const [citizenName, setCitizenName] = useState('')
  const [citizenPhone, setCitizenPhone] = useState('')
  const [language, setLanguage] = useState<PreferredLanguage>('English')
  const [submitting, setSubmitting] = useState(false)

  const [statusId, setStatusId] = useState('')
  const [statusComplaint, setStatusComplaint] = useState<Complaint | null>(null)

  const [complaints, setComplaints] = useState<ComplaintList | null>(null)
  const [filterCategory, setFilterCategory] = useState('')
  const [filterStatus, setFilterStatus] = useState('')
  const [search, setSearch] = useState('')
  const [selectedComplaint, setSelectedComplaint] = useState<Complaint | null>(null)
  const [updatingId, setUpdatingId] = useState<string | null>(null)

  const [voiceConnecting, setVoiceConnecting] = useState(false)
  const [voiceConnected, setVoiceConnected] = useState(false)
  const [voiceMessage, setVoiceMessage] = useState('')
  const [voicePlaybackReady, setVoicePlaybackReady] = useState(false)
  const roomRef = useRef<Room | null>(null)

  useEffect(() => {
    complaintsApi.health()
      .then(() => setHealth('connected'))
      .catch(() => setHealth('degraded'))
  }, [])

  async function loadComplaints(page = 1) {
    try {
      const result = await complaintsApi.list({
        page,
        pageSize: 100,
        category: filterCategory || undefined,
        status: filterStatus || undefined,
        search: search || undefined,
      })
      setComplaints(result)
    } catch (error) {
      setNotice({ type: 'error', text: error instanceof Error ? error.message : 'Could not load complaints.' })
    }
  }

  useEffect(() => {
    if (tab === 'complaints') void loadComplaints()
  }, [tab])

  async function submitComplaint(event: FormEvent) {
    event.preventDefault()
    setSubmitting(true)
    setNotice(null)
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
      setNotice({ type: 'success', text: `Complaint registered successfully. ID: ${complaint.complaint_id}` })
      setDescription('')
      setLocation('')
      setLandmark('')
      setCitizenName('')
      setCitizenPhone('')
    } catch (error) {
      setNotice({ type: 'error', text: error instanceof Error ? error.message : 'Registration failed.' })
    } finally {
      setSubmitting(false)
    }
  }

  async function checkStatus(event: FormEvent) {
    event.preventDefault()
    setStatusComplaint(null)
    setNotice(null)
    try {
      setStatusComplaint(await complaintsApi.get(statusId))
    } catch (error) {
      setNotice({ type: 'error', text: error instanceof Error ? error.message : 'Complaint not found.' })
    }
  }

  async function connectVoice() {
    setVoiceConnecting(true)
    setVoiceMessage('Connecting to the municipal voice assistant…')
    try {
      const credentials = await complaintsApi.livekitToken(
        `municipal-${crypto.randomUUID().slice(0, 8)}`,
        citizenName || 'Citizen',
      )
      const room = new Room({ adaptiveStream: true, dynacast: true })
      roomRef.current = room
      room.on(RoomEvent.TrackPublished, (publication, participant) => {
  console.log("TRACK PUBLISHED:", {
    participant: participant.identity,
    kind: publication.kind,
    source: publication.source,
    trackSid: publication.trackSid,
  });
});
room.on(RoomEvent.ParticipantConnected, (participant) => {
  console.log("PARTICIPANT JOINED:", participant.identity);
});
      room.on(RoomEvent.Connected, () => {
        setVoiceConnected(true)
        setVoiceConnecting(false)
        setVoiceMessage('Connected. Speak when the assistant is ready.')
      })
      room.on(RoomEvent.Disconnected, () => {
        setVoiceConnected(false)
        setVoiceConnecting(false)
        setVoicePlaybackReady(false)
        setVoiceMessage('Voice session disconnected.')
      })
      room.on(RoomEvent.TrackSubscribed, (track, publication,participant) => {
        if (track.kind === 'audio') {
          const element = track.attach()
          element.autoplay = true
          element.controls = false
          document.body.append(element)
          void element.play().catch(() => {
            setVoiceMessage('Audio is ready. Click the page, then try speaking again.')
          })
        }
         console.log("TRACK SUBSCRIBED:", {
    participant: participant.identity,
    kind: track.kind,
    source: publication.source,
  });
      })
      room.on(RoomEvent.AudioPlaybackStatusChanged, (playing) => {
        setVoicePlaybackReady(playing)
        if (playing) {
          setVoiceMessage('Connected and audio is playing. You can speak now.')
        } else {
          setVoiceMessage('Connected. Browser audio playback is waiting for a user gesture.')
        }
      })

      await room.connect(credentials.url, credentials.token)
      await room.localParticipant.setMicrophoneEnabled(true)
      await room.startAudio() 
      console.log("ROOM CONNECTED:", room.name);

console.log(
  "REMOTE PARTICIPANTS:",
  [...room.remoteParticipants.values()].map((p) => ({
    identity: p.identity,
    tracks: [...p.trackPublications.values()].map((t) => ({
      kind: t.kind,
      source: t.source,
      subscribed: t.isSubscribed,
    })),
  }))
); 
    } catch (error) {
      setVoiceConnecting(false)
      setVoiceConnected(false)
      setVoiceMessage(error instanceof Error ? error.message : 'Could not connect to the voice assistant.')
    }
  }

  async function enableVoiceAudio() {
    try {
      await roomRef.current?.startAudio()
      setVoicePlaybackReady(true)
      setVoiceMessage('Voice audio enabled. You can speak now.')
    } catch (error) {
      setVoiceMessage(error instanceof Error ? error.message : 'Could not enable voice audio.')
    }
  }

  async function disconnectVoice() {
    await roomRef.current?.disconnect()
    roomRef.current = null
    setVoiceConnected(false)
  }

  async function updateStatus(complaintId: string, nextStatus: ComplaintStatus) {
    setUpdatingId(complaintId)
    setNotice(null)
    try {
      const updated = await complaintsApi.updateStatus(complaintId, nextStatus)
      setComplaints((current) => current ? {
        ...current,
        items: current.items.map((item) => item.complaint_id === complaintId ? updated : item),
      } : current)
      setSelectedComplaint((current) => current?.complaint_id === complaintId ? updated : current)
      setNotice({ type: 'success', text: `${complaintId} moved to ${nextStatus}.` })
    } catch (error) {
      setNotice({ type: 'error', text: error instanceof Error ? error.message : 'Could not update status.' })
    } finally {
      setUpdatingId(null)
    }
  }

  const dashboardItems = complaints?.items ?? []
  const registeredCount = dashboardItems.filter((item) => item.status === 'Registered').length
  const activeCount = dashboardItems.filter((item) => item.status === 'Assigned' || item.status === 'In Progress').length
  const resolvedCount = dashboardItems.filter((item) => item.status === 'Resolved').length

  return (
    <main className="municipal-app">
      <header className="topbar">
        <div>
          <span className="brand-mark">M</span>
          <div>
            <strong>Municipal Connect</strong>
            <small>Citizen complaint portal</small>
          </div>
        </div>
        <span className={`health health-${health}`}><i /> API {health}</span>
      </header>

      <nav className="tabs" aria-label="Municipal services">
        <button className={tab === 'register' ? 'active' : ''} onClick={() => setTab('register')}>Register complaint</button>
        <button className={tab === 'status' ? 'active' : ''} onClick={() => setTab('status')}>Check status</button>
        <button className={tab === 'complaints' ? 'active' : ''} onClick={() => setTab('complaints')}>Officer dashboard</button>
        <button className={tab === 'voice' ? 'active' : ''} onClick={() => setTab('voice')}>Voice assistant</button>
      </nav>

      {notice && <div className={`notice ${notice.type}`}>{notice.text}</div>}

      {tab === 'register' && (
        <section className="panel wide-panel">
          <div className="section-heading">
            <span>1</span>
            <div><h1>Report a municipal issue</h1><p>Provide the details of the problem. Fields marked optional may be skipped.</p></div>
          </div>
          <form className="complaint-form" onSubmit={submitComplaint}>
            <label>Complaint category<select value={category} onChange={(event) => setCategory(event.target.value as ComplaintCategory)}>{categories.map((item) => <option key={item}>{item}</option>)}</select></label>
            <label>Preferred language<select value={language} onChange={(event) => setLanguage(event.target.value as PreferredLanguage)}><option>English</option><option>Telugu</option><option>Hindi</option><option>Telugu-English</option></select></label>
            <label className="span-two">Problem description<textarea required minLength={5} maxLength={2000} value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Describe the issue clearly" /></label>
            <label>Location<input required minLength={2} value={location} onChange={(event) => setLocation(event.target.value)} placeholder="Area or address" /></label>
            <label>Nearby landmark<input required minLength={2} value={landmark} onChange={(event) => setLandmark(event.target.value)} placeholder="Example: near bus stop" /></label>
            <label>Citizen name <em>Optional</em><input value={citizenName} onChange={(event) => setCitizenName(event.target.value)} /></label>
            <label>Citizen phone <em>Optional</em><input value={citizenPhone} onChange={(event) => setCitizenPhone(event.target.value)} placeholder="+91..." /></label>
            <button className="primary span-two" type="submit" disabled={submitting}>{submitting ? 'Registering…' : 'Register complaint'}</button>
          </form>
        </section>
      )}

      {tab === 'status' && (
        <section className="panel narrow-panel">
          <h1>Check complaint status</h1>
          <form className="status-form" onSubmit={checkStatus}>
            <input required value={statusId} onChange={(event) => setStatusId(event.target.value)} placeholder="MUN-2026-000001" />
            <button className="primary" type="submit">Check status</button>
          </form>
          {statusComplaint && <article className="status-card"><div><span>{statusComplaint.complaint_id}</span><strong>{statusComplaint.status}</strong></div><p><b>Category:</b> {statusComplaint.category}</p><p><b>Location:</b> {statusComplaint.location}</p><p><b>Landmark:</b> {statusComplaint.landmark}</p><p>{statusComplaint.description}</p></article>}
        </section>
      )}

      {tab === 'complaints' && (
        <section className="dashboard-panel">
          <div className="dashboard-heading">
            <div><span className="eyebrow">Operations overview</span><h1>Complaint dashboard</h1><p>Review, prioritize, and update municipal complaints.</p></div>
            <button className="secondary refresh-button" onClick={() => void loadComplaints(complaints?.page || 1)}>↻ Refresh</button>
          </div>

          <div className="stat-grid">
            <article className="stat-card"><span className="stat-icon blue">▥</span><div><p>Total complaints</p><strong>{complaints?.total ?? 0}</strong></div></article>
            <article className="stat-card"><span className="stat-icon amber">●</span><div><p>New / registered</p><strong>{registeredCount}</strong></div></article>
            <article className="stat-card"><span className="stat-icon purple">◷</span><div><p>In active work</p><strong>{activeCount}</strong></div></article>
            <article className="stat-card"><span className="stat-icon green">✓</span><div><p>Resolved</p><strong>{resolvedCount}</strong></div></article>
          </div>

          <div className="dashboard-table-card">
            <div className="list-tools dashboard-tools">
              <label className="search-field"><span>⌕</span><input value={search} onChange={(event) => setSearch(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') void loadComplaints() }} placeholder="Search ID, location, or citizen" /></label>
              <select aria-label="Filter by category" value={filterCategory} onChange={(event) => setFilterCategory(event.target.value)}><option value="">All categories</option>{categories.map((item) => <option key={item}>{item}</option>)}</select>
              <select aria-label="Filter by status" value={filterStatus} onChange={(event) => setFilterStatus(event.target.value)}><option value="">All statuses</option>{statuses.map((item) => <option key={item}>{item}</option>)}</select>
              <button className="primary filter-button" onClick={() => void loadComplaints()}>Apply filters</button>
            </div>

            <div className="table-wrap">
              <table className="complaints-table">
                <thead><tr><th>Complaint</th><th>Category</th><th>Location</th><th>Citizen</th><th>Status</th><th>Registered</th><th /></tr></thead>
                <tbody>
                  {complaints?.items.map((item) => (
                    <tr key={item.complaint_id} className={selectedComplaint?.complaint_id === item.complaint_id ? 'selected-row' : ''}>
                      <td><button className="id-button" onClick={() => setSelectedComplaint(item)}>{item.complaint_id}</button></td>
                      <td><span className="category-text">{item.category}</span></td>
                      <td><div className="location-cell"><strong>{item.location}</strong><small>{item.landmark}</small></div></td>
                      <td>{item.citizen_name || 'Anonymous'}<small className="cell-subtext">{item.preferred_language}</small></td>
                      <td><select className={`status-select status-${item.status.toLowerCase().replaceAll(' ', '-')}`} aria-label={`Status for ${item.complaint_id}`} value={item.status} disabled={updatingId === item.complaint_id} onChange={(event) => void updateStatus(item.complaint_id, event.target.value as ComplaintStatus)}>{statuses.map((status) => <option key={status}>{status}</option>)}</select></td>
                      <td><div className="date-cell"><strong>{new Date(item.created_at).toLocaleDateString()}</strong><small>{new Date(item.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</small></div></td>
                      <td><button className="row-action" aria-label={`View ${item.complaint_id}`} onClick={() => setSelectedComplaint(item)}>›</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {!complaints?.items.length && <p className="empty"><span>⌕</span>No complaints found. Try changing your filters.</p>}
            {complaints && complaints.total_pages > 1 && <div className="pager"><button className="secondary" disabled={complaints.page <= 1} onClick={() => void loadComplaints(complaints.page - 1)}>← Previous</button><span>Page {complaints.page} of {complaints.total_pages}</span><button className="secondary" disabled={complaints.page >= complaints.total_pages} onClick={() => void loadComplaints(complaints.page + 1)}>Next →</button></div>}
          </div>

          {selectedComplaint && (
            <aside className="detail-drawer" aria-label="Complaint details">
              <div className="drawer-header"><div><span>Complaint details</span><strong>{selectedComplaint.complaint_id}</strong></div><button aria-label="Close details" onClick={() => setSelectedComplaint(null)}>×</button></div>
              <div className="drawer-status"><span className="status-pill">{selectedComplaint.status}</span><small>Updated {new Date(selectedComplaint.updated_at).toLocaleString()}</small></div>
              <dl>
                <div><dt>Category</dt><dd>{selectedComplaint.category}</dd></div>
                <div><dt>Location</dt><dd>{selectedComplaint.location}</dd></div>
                <div><dt>Landmark</dt><dd>{selectedComplaint.landmark}</dd></div>
                <div><dt>Citizen</dt><dd>{selectedComplaint.citizen_name || 'Anonymous'}</dd></div>
                <div><dt>Phone</dt><dd>{selectedComplaint.citizen_phone || 'Not provided'}</dd></div>
                <div><dt>Language</dt><dd>{selectedComplaint.preferred_language}</dd></div>
              </dl>
              <div className="drawer-description"><dt>Issue description</dt><p>{selectedComplaint.description}</p></div>
              <label className="drawer-status-control">Change status<select value={selectedComplaint.status} disabled={updatingId === selectedComplaint.complaint_id} onChange={(event) => void updateStatus(selectedComplaint.complaint_id, event.target.value as ComplaintStatus)}>{statuses.map((status) => <option key={status}>{status}</option>)}</select></label>
            </aside>
          )}
        </section>
      )}

      {tab === 'voice' && (
        <section className="panel narrow-panel voice-panel">
          <div className={`voice-orb ${voiceConnected ? 'live' : ''}`}><span>🎙</span></div>
          <h1>Municipal voice assistant</h1>
          <p>Speak in Telugu, Hindi, English, or Telugu-English.</p>
          <p className="voice-message">{voiceMessage || 'Start a secure voice session to register or check a complaint.'}</p>
          {voiceConnected ? (
            <div className="voice-actions">
              {!voicePlaybackReady && <button className="primary" onClick={() => void enableVoiceAudio()}>Enable voice audio</button>}
              <button className="danger" onClick={() => void disconnectVoice()}><span>■</span> End voice call</button>
            </div>
          ) : (
            <button className="primary" disabled={voiceConnecting} onClick={() => void connectVoice()}>{voiceConnecting ? 'Connecting…' : 'Start voice call'}</button>
          )}
        </section>
      )}
    </main>
  )
}

export default App

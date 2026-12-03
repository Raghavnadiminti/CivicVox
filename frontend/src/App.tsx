import { useEffect, useState } from 'react'
import './App.css'
import { complaintsApi } from './api'
import { CitizenPortal, type CitizenSection } from './components/CitizenPortal'
import { BrandIcon, CloseIcon } from './components/Icons'
import { OfficerDashboard } from './components/OfficerDashboard'

type View = CitizenSection | 'officer'

function parseHashView(): View {
  const raw = window.location.hash.replace(/^#\/?/, '').toLowerCase()
  if (raw === 'officer' || raw.startsWith('officer/')) return 'officer'
  if (raw === 'status' || raw === 'citizen/status') return 'status'
  if (raw === 'voice' || raw === 'citizen/voice') return 'voice'
  return 'register'
}

function App() {
  const [view, setView] = useState<View>(parseHashView)
  const [health, setHealth] = useState<'checking' | 'connected' | 'degraded'>('checking')
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null)

  useEffect(() => {
    complaintsApi
      .health()
      .then(() => setHealth('connected'))
      .catch(() => setHealth('degraded'))
  }, [])

  useEffect(() => {
    function handleHashChange() {
      setView(parseHashView())
      setNotice(null)
    }
    window.addEventListener('hashchange', handleHashChange)
    return () => window.removeEventListener('hashchange', handleHashChange)
  }, [])

  function navigate(next: View) {
    setView(next)
    setNotice(null)
    window.location.hash = `#/${next}`
  }

  return (
    <div className="app-frame">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="topbar-left">
            <a
              href="#/register"
              className="brand-link"
              onClick={(event) => {
                event.preventDefault()
                navigate('register')
              }}
            >
              <BrandIcon className="brand-svg" />
              <span>CivicDesk</span>
            </a>

            <nav className="main-nav" aria-label="Primary navigation">
              <a
                href="#/register"
                className={view === 'register' ? 'active' : ''}
                onClick={(event) => {
                  event.preventDefault()
                  navigate('register')
                }}
              >
                Report issue
              </a>
              <a
                href="#/status"
                className={view === 'status' ? 'active' : ''}
                onClick={(event) => {
                  event.preventDefault()
                  navigate('status')
                }}
              >
                Check status
              </a>
              <a
                href="#/voice"
                className={view === 'voice' ? 'active' : ''}
                onClick={(event) => {
                  event.preventDefault()
                  navigate('voice')
                }}
              >
                Voice desk
              </a>
            </nav>
          </div>

          <div className="topbar-right">
            <a
              href="#/officer"
              className={`officer-link ${view === 'officer' ? 'active' : ''}`}
              onClick={(event) => {
                event.preventDefault()
                navigate('officer')
              }}
            >
              Officer dashboard
            </a>
            <span className={`health health-${health}`} title="Backend API status">
              <i />
              <span>{health === 'connected' ? 'Online' : health === 'degraded' ? 'Offline' : 'Checking'}</span>
            </span>
          </div>
        </div>
      </header>

      <main className="municipal-app">
        {notice && (
          <div className={`notice ${notice.type}`} role="alert">
            <span>{notice.text}</span>
            <button
              type="button"
              className="notice-dismiss"
              aria-label="Dismiss notification"
              onClick={() => setNotice(null)}
            >
              <CloseIcon className="btn-icon" />
            </button>
          </div>
        )}

        {view === 'officer' ? (
          <OfficerDashboard onNotice={setNotice} />
        ) : (
          <CitizenPortal
            section={view}
            onSectionChange={navigate}
            onNotice={setNotice}
          />
        )}
      </main>
    </div>
  )
}

export default App

import { useCallback, useEffect, useState } from 'react'
import {
  complaintsApi,
  type Complaint,
  type ComplaintCategory,
  type ComplaintList,
  type ComplaintStatus,
} from '../api'
import {
  ChevronLeftIcon,
  ChevronRightIcon,
  CloseIcon,
  RefreshIcon,
  SearchIcon,
} from './Icons'

const CATEGORIES: ComplaintCategory[] = [
  'Garbage collection',
  'Road damage',
  'Drainage',
  'Water supply',
  'Streetlights',
  'Public sanitation',
  'Other',
]

const STATUSES: ComplaintStatus[] = ['Registered', 'Assigned', 'In Progress', 'Resolved', 'Rejected']

interface OfficerDashboardProps {
  onNotice: (notice: { type: 'success' | 'error'; text: string } | null) => void
}

export function OfficerDashboard({ onNotice }: OfficerDashboardProps) {
  const [complaints, setComplaints] = useState<ComplaintList | null>(null)
  const [loading, setLoading] = useState(false)
  const [filterCategory, setFilterCategory] = useState('')
  const [filterStatus, setFilterStatus] = useState('')
  const [search, setSearch] = useState('')
  const [selectedComplaint, setSelectedComplaint] = useState<Complaint | null>(null)
  const [updatingId, setUpdatingId] = useState<string | null>(null)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)

  const loadComplaints = useCallback(
    async (page = 1, overrides?: { category?: string; status?: string; search?: string }) => {
      setLoading(true)
      try {
        const nextCategory = overrides?.category !== undefined ? overrides.category : filterCategory
        const nextStatus = overrides?.status !== undefined ? overrides.status : filterStatus
        const nextSearch = overrides?.search !== undefined ? overrides.search : search

        const result = await complaintsApi.list({
          page,
          pageSize: 20,
          category: nextCategory || undefined,
          status: nextStatus || undefined,
          search: nextSearch || undefined,
        })
        setComplaints(result)
        setLastUpdated(new Date())
      } catch (error) {
        onNotice({
          type: 'error',
          text: error instanceof Error ? error.message : 'Could not load complaints.',
        })
      } finally {
        setLoading(false)
      }
    },
    [filterCategory, filterStatus, search, onNotice],
  )

  useEffect(() => {
    let ignore = false
    complaintsApi
      .list({ page: 1, pageSize: 20 })
      .then((result) => {
        if (!ignore) {
          setComplaints(result)
          setLastUpdated(new Date())
        }
      })
      .catch((error) => {
        if (!ignore) {
          onNotice({
            type: 'error',
            text: error instanceof Error ? error.message : 'Could not load complaints.',
          })
        }
      })
    return () => {
      ignore = true
    }
  }, [onNotice])

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setSelectedComplaint(null)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

  async function updateStatus(complaintId: string, nextStatus: ComplaintStatus) {
    setUpdatingId(complaintId)
    onNotice(null)
    try {
      const updated = await complaintsApi.updateStatus(complaintId, nextStatus)
      setComplaints((current) =>
        current
          ? {
              ...current,
              items: current.items.map((item) => (item.complaint_id === complaintId ? updated : item)),
            }
          : current,
      )
      setSelectedComplaint((current) => (current?.complaint_id === complaintId ? updated : current))
      onNotice({ type: 'success', text: `${complaintId} updated to ${nextStatus}.` })
    } catch (error) {
      onNotice({
        type: 'error',
        text: error instanceof Error ? error.message : 'Could not update status.',
      })
    } finally {
      setUpdatingId(null)
    }
  }

  function clearFilters() {
    setSearch('')
    setFilterCategory('')
    setFilterStatus('')
    void loadComplaints(1, { category: '', status: '', search: '' })
  }

  const dashboardItems = complaints?.items ?? []
  const registeredCount = dashboardItems.filter((item) => item.status === 'Registered').length
  const activeCount = dashboardItems.filter(
    (item) => item.status === 'Assigned' || item.status === 'In Progress',
  ).length
  const resolvedCount = dashboardItems.filter((item) => item.status === 'Resolved').length
  const hasActiveFilters = Boolean(search || filterCategory || filterStatus)

  return (
    <section className="dashboard-panel">
      <div className="dashboard-heading">
        <div>
          <h1>Complaint queue</h1>
          <p>
            Review citizen submissions and update resolution status.
            {lastUpdated && (
              <span className="sync-time">
                {' '}Synced {lastUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}.
              </span>
            )}
          </p>
        </div>
        <button
          className="secondary"
          disabled={loading}
          onClick={() => void loadComplaints(complaints?.page || 1)}
        >
          <RefreshIcon className={`btn-icon ${loading ? 'spin' : ''}`} />
          <span>{loading ? 'Refreshing...' : 'Refresh'}</span>
        </button>
      </div>

      <div className="metrics-strip">
        <div className="metric-cell">
          <span>Total matching</span>
          <strong>{complaints?.total ?? 0}</strong>
        </div>
        <div className="metric-cell">
          <span>New / registered</span>
          <strong>{registeredCount}</strong>
        </div>
        <div className="metric-cell">
          <span>Assigned / active</span>
          <strong>{activeCount}</strong>
        </div>
        <div className="metric-cell">
          <span>Resolved (page)</span>
          <strong>{resolvedCount}</strong>
        </div>
      </div>

      <div className="dashboard-table-card">
        <div className="dashboard-tools">
          <div className="search-field">
            <SearchIcon className="search-icon" />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter') void loadComplaints(1)
              }}
              placeholder="Search ID, location, landmark, or citizen"
            />
          </div>
          <select
            aria-label="Filter by category"
            value={filterCategory}
            onChange={(event) => {
              const next = event.target.value
              setFilterCategory(next)
              void loadComplaints(1, { category: next })
            }}
          >
            <option value="">All categories</option>
            {CATEGORIES.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
          <select
            aria-label="Filter by status"
            value={filterStatus}
            onChange={(event) => {
              const next = event.target.value
              setFilterStatus(next)
              void loadComplaints(1, { status: next })
            }}
          >
            <option value="">All statuses</option>
            {STATUSES.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
          <div className="tool-actions">
            <button className="primary" onClick={() => void loadComplaints(1)}>
              Apply
            </button>
            {hasActiveFilters && (
              <button className="secondary" onClick={clearFilters}>
                Clear
              </button>
            )}
          </div>
        </div>

        <div className="table-wrap">
          <table className="complaints-table">
            <thead>
              <tr>
                <th>Complaint ID</th>
                <th>Category</th>
                <th>Location</th>
                <th>Citizen</th>
                <th>Status</th>
                <th>Registered</th>
                <th aria-label="Details" />
              </tr>
            </thead>
            <tbody>
              {complaints?.items.map((item) => (
                <tr
                  key={item.complaint_id}
                  className={selectedComplaint?.complaint_id === item.complaint_id ? 'selected-row' : ''}
                >
                  <td>
                    <button className="id-button" onClick={() => setSelectedComplaint(item)}>
                      {item.complaint_id}
                    </button>
                  </td>
                  <td>
                    <span className="category-pill">{item.category}</span>
                  </td>
                  <td>
                    <div className="location-cell">
                      <strong>{item.location}</strong>
                      <small>{item.landmark}</small>
                    </div>
                  </td>
                  <td>
                    <div className="citizen-cell">
                      <span>{item.citizen_name || 'Anonymous'}</span>
                      <small className="cell-subtext">{item.preferred_language}</small>
                    </div>
                  </td>
                  <td>
                    <select
                      className={`status-select status-${item.status.toLowerCase().replaceAll(' ', '-')}`}
                      aria-label={`Status for ${item.complaint_id}`}
                      value={item.status}
                      disabled={updatingId === item.complaint_id}
                      onChange={(event) =>
                        void updateStatus(item.complaint_id, event.target.value as ComplaintStatus)
                      }
                    >
                      {STATUSES.map((status) => (
                        <option key={status} value={status}>{status}</option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <div className="date-cell">
                      <strong>{new Date(item.created_at).toLocaleDateString()}</strong>
                      <small>
                        {new Date(item.created_at).toLocaleTimeString([], {
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </small>
                    </div>
                  </td>
                  <td>
                    <button
                      className="row-action"
                      aria-label={`View ${item.complaint_id}`}
                      onClick={() => setSelectedComplaint(item)}
                    >
                      <ChevronRightIcon className="row-action-icon" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {!complaints?.items.length && (
          <div className="empty">
            <p>{loading ? 'Loading complaints...' : 'No complaints match your current filters.'}</p>
          </div>
        )}

        {complaints && complaints.total_pages > 1 && (
          <div className="pager">
            <button
              className="secondary small-btn"
              disabled={complaints.page <= 1 || loading}
              onClick={() => void loadComplaints(complaints.page - 1)}
            >
              <ChevronLeftIcon className="btn-icon" />
              <span>Previous</span>
            </button>
            <span className="pager-text">
              Page {complaints.page} of {complaints.total_pages}
            </span>
            <button
              className="secondary small-btn"
              disabled={complaints.page >= complaints.total_pages || loading}
              onClick={() => void loadComplaints(complaints.page + 1)}
            >
              <span>Next</span>
              <ChevronRightIcon className="btn-icon" />
            </button>
          </div>
        )}
      </div>

      {selectedComplaint && (
        <>
          <div className="drawer-backdrop" onClick={() => setSelectedComplaint(null)} />
          <aside className="detail-drawer" aria-label="Complaint details">
            <div className="drawer-header">
              <div>
                <span>Complaint record</span>
                <strong>{selectedComplaint.complaint_id}</strong>
              </div>
              <button aria-label="Close details" onClick={() => setSelectedComplaint(null)}>
                <CloseIcon className="btn-icon" />
              </button>
            </div>

            <div className="drawer-status">
              <span
                className={`status-badge status-${selectedComplaint.status.toLowerCase().replaceAll(' ', '-')}`}
              >
                {selectedComplaint.status}
              </span>
              <small>Updated {new Date(selectedComplaint.updated_at).toLocaleString()}</small>
            </div>

            <dl>
              <div><dt>Category</dt><dd>{selectedComplaint.category}</dd></div>
              <div><dt>Location</dt><dd>{selectedComplaint.location}</dd></div>
              <div><dt>Landmark</dt><dd>{selectedComplaint.landmark}</dd></div>
              <div><dt>Citizen</dt><dd>{selectedComplaint.citizen_name || 'Anonymous'}</dd></div>
              <div><dt>Phone</dt><dd>{selectedComplaint.citizen_phone || 'Not provided'}</dd></div>
              <div><dt>Language</dt><dd>{selectedComplaint.preferred_language}</dd></div>
              <div><dt>Registered</dt><dd>{new Date(selectedComplaint.created_at).toLocaleString()}</dd></div>
            </dl>

            <div className="drawer-description">
              <span className="desc-title">Issue description</span>
              <p>{selectedComplaint.description}</p>
            </div>

            <label className="drawer-status-control">
              <span>Update status</span>
              <select
                value={selectedComplaint.status}
                disabled={updatingId === selectedComplaint.complaint_id}
                onChange={(event) =>
                  void updateStatus(
                    selectedComplaint.complaint_id,
                    event.target.value as ComplaintStatus,
                  )
                }
              >
                {STATUSES.map((status) => (
                  <option key={status} value={status}>{status}</option>
                ))}
              </select>
            </label>
          </aside>
        </>
      )}
    </section>
  )
}

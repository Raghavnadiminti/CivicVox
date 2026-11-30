export type ComplaintCategory =
  | 'Garbage collection'
  | 'Road damage'
  | 'Drainage'
  | 'Water supply'
  | 'Streetlights'
  | 'Public sanitation'
  | 'Other'

export type ComplaintStatus = 'Registered' | 'Assigned' | 'In Progress' | 'Resolved' | 'Rejected'
export type PreferredLanguage = 'English' | 'Telugu' | 'Hindi' | 'Telugu-English'

export interface Complaint {
  complaint_id: string
  category: ComplaintCategory
  description: string
  location: string
  landmark: string
  citizen_name: string | null
  citizen_phone: string | null
  preferred_language: PreferredLanguage
  status: ComplaintStatus
  created_at: string
  updated_at: string
}

export interface ComplaintCreate {
  category: ComplaintCategory
  description: string
  location: string
  landmark: string
  citizen_name?: string
  citizen_phone?: string
  preferred_language: PreferredLanguage
}

export interface ComplaintList {
  items: Complaint[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface LiveKitToken {
  url: string
  token: string
  room_name: string
}

const API_URL = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') || 'http://127.0.0.1:8000'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...init?.headers,
    },
  })

  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data?.detail
    throw new Error(typeof detail === 'string' ? detail : detail?.detail || 'Request failed')
  }
  return data as T
}

export const complaintsApi = {
  create(payload: ComplaintCreate, idempotencyKey: string) {
    return request<Complaint>('/api/v1/complaints', {
      method: 'POST',
      body: JSON.stringify(payload),
      headers: { 'Idempotency-Key': idempotencyKey },
    })
  },
  get(complaintId: string) {
    return request<Complaint>(`/api/v1/complaints/${encodeURIComponent(complaintId.trim().toUpperCase())}`)
  },
  updateStatus(complaintId: string, status: ComplaintStatus) {
    return request<Complaint>(`/api/v1/complaints/${encodeURIComponent(complaintId.trim().toUpperCase())}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    })
  },
  list(params: { page?: number; pageSize?: number; category?: string; status?: string; search?: string } = {}) {
    const searchParams = new URLSearchParams()
    searchParams.set('page', String(params.page || 1))
    searchParams.set('page_size', String(params.pageSize || 20))
    if (params.category) searchParams.set('category', params.category)
    if (params.status) searchParams.set('status', params.status)
    if (params.search) searchParams.set('search', params.search)
    return request<ComplaintList>(`/api/v1/complaints?${searchParams}`)
  },
  health() {
    return request<{ status: string; database: string }>('/health')
  },
  livekitToken(roomName: string, participantName: string) {
    return request<LiveKitToken>('/api/v1/livekit/token', {
      method: 'POST',
      body: JSON.stringify({ room_name: roomName, participant_name: participantName }),
    })
  },
}

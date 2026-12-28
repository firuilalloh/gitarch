import { useAuth } from '../composables/useAuth.js'

const ROOM_COLORS = {
  bedroom: '#a5b4fc',
  bath: '#93c5fd',
  living: '#86efac',
  service: '#fdba74',
  outdoor: '#fde68a',
  garden: '#6ee7b7',
  terrace: '#fde68a',
  carport: '#c4b5fd',
  corridor: '#cbd5e1',
}

function roomType(room) {
  return String(room.tipe || room.room_type || '').toLowerCase()
}

function layoutRooms(layout) {
  if (Array.isArray(layout?.ruangan)) return layout.ruangan
  return layout?.floors?.[0]?.rooms || []
}

function createPreviewRooms(project, layout) {
  const rooms = layoutRooms(layout)
  if (!rooms.length) return []

  const lotWidth = Number(layout?.kavling?.lebar || layout?.lot?.width_m || project.width) || 6
  const lotLength = Number(layout?.kavling?.panjang || layout?.lot?.depth_m || project.length) || 10

  return rooms
    .map((room) => {
      const x = Number(room.x)
      const y = Number(room.z ?? room.y)
      const width = Number(room.w)
      const length = Number(room.l ?? room.h)
      if (![x, y, width, length].every(Number.isFinite) || width <= 0 || length <= 0) return null

      const type = roomType(room)
      return {
        x: 8 + (x / lotWidth) * 84,
        y: 8 + (y / lotLength) * 104,
        w: (width / lotWidth) * 84,
        h: (length / lotLength) * 104,
        color: ROOM_COLORS[type] || '#c4b5fd',
      }
    })
    .filter(Boolean)
}

function formatUpdatedAt(value) {
  if (!value) return 'Belum disimpan'
  const timestamp = new Date(value).getTime()
  if (!Number.isFinite(timestamp)) return 'Belum disimpan'

  const seconds = Math.max(0, Math.floor((Date.now() - timestamp) / 1000))
  if (seconds < 60) return 'Baru saja'
  if (seconds < 3600) return `${Math.floor(seconds / 60)} menit lalu`
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} jam lalu`
  if (seconds < 172800) return 'Kemarin'
  return new Intl.DateTimeFormat('id-ID', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(new Date(timestamp))
}

function toOptionalNumber(value) {
  if (value === null || value === undefined || value === '') return null
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

function normalizeProject(row) {
  const layout = row.layout_json && typeof row.layout_json === 'object' ? row.layout_json : {}
  const widthValue = toOptionalNumber(row.lot_width_m ?? row.width)
  const lengthValue = toOptionalNumber(row.lot_depth_m ?? row.length)
  const width = widthValue !== null && widthValue > 0 ? widthValue : null
  const length = lengthValue !== null && lengthValue > 0 ? lengthValue : null
  const hasLotSize = width !== null && length !== null
  const rooms = layoutRooms(layout)
  const roomsCount = toOptionalNumber(row.rooms_count)

  return {
    ...row,
    id: String(row.id),
    title: row.title || 'Project Tanpa Nama',
    tag: row.tag || '',
    width,
    length,
    hasLotSize,
    rooms: roomsCount !== null ? roomsCount : rooms.length,
    kdb: toOptionalNumber(row.kdb),
    updatedAt: formatUpdatedAt(row.updated_at || row.created_at),
    previewRooms: createPreviewRooms({ width: width ?? 6, length: length ?? 10 }, layout),
  }
}

async function apiRequest(path, options = {}) {
  const { authenticatedFetch } = useAuth()
  const response = await authenticatedFetch(path, options)

  let data
  try {
    data = await response.json()
  } catch {
    data = null
  }

  if (!response.ok) {
    const message =
      (typeof data?.detail === 'string' && data.detail) ||
      (typeof data?.error === 'string' && data.error) ||
      (typeof data?.message === 'string' && data.message) ||
      'Permintaan proyek gagal. Silakan coba lagi.'
    const error = new Error(message)
    error.status = response.status
    throw error
  }

  if (!data) throw new Error('Backend mengembalikan respons proyek yang tidak valid.')
  return data
}

export async function fetchProjects() {
  const data = await apiRequest('/api/projects')
  return (Array.isArray(data.projects) ? data.projects : []).map(normalizeProject)
}

export async function fetchProject(projectId) {
  return apiRequest(`/api/projects/${encodeURIComponent(projectId)}`)
}

export async function createProject(title) {
  const cleanedTitle = String(title || '').trim()
  if (cleanedTitle.length < 2) throw new Error('Nama proyek minimal 2 karakter.')

  const data = await apiRequest('/api/projects', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: cleanedTitle }),
  })

  if (!data.project) throw new Error('Backend tidak mengembalikan proyek yang baru dibuat.')
  return normalizeProject(data.project)
}

export async function updateProject(projectId, updates) {
  const data = await apiRequest(`/api/projects/${encodeURIComponent(projectId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(updates),
  })

  if (!data.project) throw new Error('Backend tidak mengembalikan proyek yang diperbarui.')
  return normalizeProject(data.project)
}

export async function deleteProject(projectId) {
  return apiRequest(`/api/projects/${encodeURIComponent(projectId)}`, { method: 'DELETE' })
}

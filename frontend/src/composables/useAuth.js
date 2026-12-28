import { computed, ref } from 'vue'

const API_BASE = String(import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')
const TOKEN_KEY = 'token'
const REFRESH_TOKEN_KEY = 'refresh_token'
const USER_KEY = 'user'

function readStorage(key) {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

function readStoredUser() {
  try {
    const value = readStorage(USER_KEY)
    return value ? JSON.parse(value) : null
  } catch {
    return null
  }
}

const token = ref(readStorage(TOKEN_KEY))
const refreshToken = ref(readStorage(REFRESH_TOKEN_KEY))
const user = ref(readStoredUser())
let sessionValidated = false
let restoreSessionPromise

function persistSession(accessToken, nextRefreshToken, userData) {
  token.value = accessToken
  refreshToken.value = nextRefreshToken || null
  user.value = userData || null
  sessionValidated = true

  try {
    localStorage.setItem(TOKEN_KEY, accessToken)
    if (nextRefreshToken) localStorage.setItem(REFRESH_TOKEN_KEY, nextRefreshToken)
    else localStorage.removeItem(REFRESH_TOKEN_KEY)
    if (userData) localStorage.setItem(USER_KEY, JSON.stringify(userData))
    else localStorage.removeItem(USER_KEY)
  } catch {
    // The in-memory session remains usable if browser storage is unavailable.
  }
}

function clearSession() {
  token.value = null
  refreshToken.value = null
  user.value = null
  sessionValidated = false
  restoreSessionPromise = undefined

  try {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  } catch {
    // Nothing else to clear when browser storage is unavailable.
  }
}

async function readResponse(response, fallbackMessage) {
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
      fallbackMessage
    const error = new Error(message)
    error.status = response.status
    throw error
  }

  if (!data) throw new Error('Server mengembalikan respons yang tidak valid.')
  return data
}

async function request(path, options = {}, fallbackMessage = 'Permintaan autentikasi gagal.') {
  let response
  try {
    response = await fetch(`${API_BASE}${path}`, options)
  } catch {
    throw new Error('Backend tidak dapat dijangkau. Periksa koneksi dan konfigurasi API.')
  }
  return readResponse(response, fallbackMessage)
}

function authHeaders() {
  return token.value ? { Authorization: `Bearer ${token.value}` } : {}
}

function applyAuthResponse(data) {
  if (!data?.access_token) throw new Error('Respons backend tidak menyertakan access token.')
  persistSession(data.access_token, data.refresh_token, data.user)
  return data.user
}

async function refreshSession() {
  if (!refreshToken.value) {
    clearSession()
    return false
  }

  try {
    const data = await request(
      '/api/auth/refresh',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken.value }),
      },
      'Sesi berakhir. Silakan masuk kembali.',
    )
    applyAuthResponse(data)
    return true
  } catch {
    clearSession()
    return false
  }
}

async function fetchCurrentUser() {
  return request(
    '/api/auth/me',
    { headers: authHeaders() },
    'Sesi tidak valid. Silakan masuk kembali.',
  )
}

async function restoreSession() {
  if (!token.value) return false
  if (sessionValidated) return true
  if (restoreSessionPromise) return restoreSessionPromise

  restoreSessionPromise = (async () => {
    try {
      const currentUser = await fetchCurrentUser()
      user.value = currentUser
      try {
        localStorage.setItem(USER_KEY, JSON.stringify(currentUser))
      } catch {
        // Keep the current user in memory if storage is unavailable.
      }
      sessionValidated = true
      return true
    } catch (error) {
      if (error.status === 401) {
        const refreshed = await refreshSession()
        if (!refreshed) return false

        try {
          const currentUser = await fetchCurrentUser()
          user.value = currentUser
          localStorage.setItem(USER_KEY, JSON.stringify(currentUser))
          sessionValidated = true
          return true
        } catch {
          clearSession()
          return false
        }
      }

      // Keep the saved session during a temporary network/server issue; retry on the next navigation.
      return Boolean(token.value)
    } finally {
      restoreSessionPromise = undefined
    }
  })()

  return restoreSessionPromise
}

async function signInWithPassword(email, password) {
  const data = await request(
    '/api/auth/login',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    },
    'Email atau password salah.',
  )
  applyAuthResponse(data)
  return data
}

async function signUpWithPassword({ fullName, email, password }) {
  const data = await request(
    '/api/auth/register',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ full_name: fullName, email, password }),
    },
    'Gagal mendaftar.',
  )
  if (data.access_token) applyAuthResponse(data)
  return data
}

function signInWithGoogle(redirectTo = `${window.location.origin}/login`) {
  const url = new URL(`${API_BASE}/api/auth/google`, window.location.origin)
  url.searchParams.set('redirect_to', redirectTo)
  window.location.assign(url.toString())
}

async function completeGoogleSignIn(code, codeVerifier) {
  const data = await request(
    '/api/auth/google/callback',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code, ...(codeVerifier ? { code_verifier: codeVerifier } : {}) }),
    },
    'Gagal memverifikasi login Google. Silakan ulangi proses masuk.',
  )
  applyAuthResponse(data)
  return data
}

async function authenticatedFetch(path, options = {}) {
  const sendRequest = () =>
    fetch(`${API_BASE}${path}`, {
      ...options,
      headers: { ...options.headers, ...authHeaders() },
    })

  let response
  try {
    response = await sendRequest()
  } catch {
    throw new Error('Backend tidak dapat dijangkau. Periksa koneksi dan konfigurasi API.')
  }

  if (response.status !== 401) return response
  if (!(await refreshSession())) return response

  try {
    return await sendRequest()
  } catch {
    throw new Error('Backend tidak dapat dijangkau. Periksa koneksi dan konfigurasi API.')
  }
}

async function logout() {
  const currentToken = token.value
  try {
    if (currentToken) {
      await fetch(`${API_BASE}/api/auth/logout`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${currentToken}` },
      })
    }
  } catch {
    // Always clear the local session, even when the backend is unavailable.
  } finally {
    clearSession()
  }
}

export function useAuth() {
  return {
    token,
    refreshToken,
    user,
    isAuthenticated: computed(() => Boolean(token.value)),
    signInWithPassword,
    signUpWithPassword,
    signInWithGoogle,
    completeGoogleSignIn,
    authenticatedFetch,
    refreshSession,
    restoreSession,
    logout,
  }
}

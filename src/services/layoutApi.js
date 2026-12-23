const API_BASE = String(import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')
const ENDPOINT = `${API_BASE}/api/generate-layout`
const MODELS_ENDPOINT = `${API_BASE}/api/gemini/models`

async function readJson(response) {
  try {
    return await response.json()
  } catch {
    return null
  }
}

export async function fetchGeminiModels() {
  const response = await fetch(MODELS_ENDPOINT)
  const result = await readJson(response)

  if (!response.ok || !result) {
    throw new Error('Daftar model Gemini tidak dapat dimuat.')
  }

  return result
}

export async function generateLayout(input, currentLayout, model) {
  const response = await fetch(ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...input, layoutSaatIni: currentLayout, model }),
  })
  const result = await readJson(response)

  if (!result) {
    throw new Error('Backend belum terhubung atau mengembalikan respons yang tidak valid.')
  }

  if (!response.ok) {
    throw new Error(result.error || 'Layout tidak dapat dibuat.')
  }

  return {
    layout: result,
    model: response.headers.get('X-Gemini-Model') || model || '',
  }
}

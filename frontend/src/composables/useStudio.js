import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { presets } from '../data/presets.js'
import { downloadPlan } from '../services/downloadPlan.js'
import { fetchGeminiModels, generateLayout as requestLayout } from '../services/layoutApi.js'
import { updateProject } from '../services/projectsApi.js'

const OUTDOOR_TYPES = new Set(['garden', 'outdoor'])

const FALLBACK_MODEL_OPTIONS = [
  { id: 'gemini-3.5-flash-lite', label: 'Gemini 3.5 Flash Lite' },
  { id: 'gemini-3.8-flash', label: 'Gemini 3.8 Flash' },
  { id: 'gemini-3.7-flash', label: 'Gemini 3.7 Flash' },
  { id: 'gemini-3.6-flash', label: 'Gemini 3.6 Flash' },
  { id: 'gemini-3.5-flash', label: 'Gemini 3.5 Flash' },
  { id: 'gemini-3.1-flash-lite', label: 'Gemini 3.1 Flash Lite' },
  { id: 'gemini-4-hydrogen', label: 'Gemini 4 Hydrogen' },
  { id: 'gemini-helium', label: 'Gemini Helium' },
  { id: 'gemini-4-helium', label: 'Gemini 4 Helium' },
]

function toOptionalNumber(value) {
  if (value === null || value === undefined || value === '') return null
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

function createEmptyInput() {
  return {
    lebar: null,
    panjang: null,
    kamarTidur: null,
    kamarMandi: null,
    preferensi: '',
    ruangKeluarga: false,
    teras: false,
    garasi: false,
    mushola: false,
  }
}

function deriveFacilities(layout, brief) {
  const rooms = Array.isArray(layout?.ruangan) ? layout.ruangan : []
  const roomNames = rooms.map((room) => String(room.nama || '').toLowerCase())
  const briefText = String(brief || '').toLowerCase()
  const hasRoom = (keywords) =>
    roomNames.some((name) => keywords.some((keyword) => name.includes(keyword)))
  const mentions = (keywords) =>
    keywords.some(
      (keyword) => briefText.includes(keyword) && !briefText.includes(`tanpa ${keyword}`),
    )

  return {
    ruangKeluarga:
      hasRoom(['keluarga', 'ruang tamu']) || mentions(['ruang keluarga', 'ruang tamu']),
    teras: hasRoom(['teras']) || mentions(['teras']),
    garasi: hasRoom(['carport', 'garasi']) || mentions(['garasi', 'carport']),
    mushola: hasRoom(['mushola', 'musala']) || mentions(['mushola', 'musala']),
  }
}

function createEmptyLayout(width = null, length = null) {
  const hasSize = toOptionalNumber(width) !== null && toOptionalNumber(length) !== null
  return {
    kavling: {
      lebar: width,
      panjang: length,
      luas_total: hasSize ? Number(width) * Number(length) : 0,
    },
    analisis_ruang: '',
    ruangan: [],
  }
}

export function useStudio({ empty = false } = {}) {
  const input = ref(
    empty
      ? createEmptyInput()
      : {
          ...createEmptyInput(),
          ...presets[0].input,
          ...deriveFacilities(presets[0].layout, presets[0].input.preferensi),
        },
  )
  const layout = ref(empty ? createEmptyLayout() : structuredClone(presets[0].layout))
  const selectedId = ref(empty ? null : 'r2')
  const projectId = ref('')
  const projectTitle = ref('')
  const busy = ref(false)
  const elapsedSeconds = ref(0)
  const toast = ref('')
  const assistantReply = ref('')
  const customPlan = ref(false)
  const modelOptions = ref(FALLBACK_MODEL_OPTIONS)
  const selectedModel = ref(FALLBACK_MODEL_OPTIONS[0].id)
  let toastTimer
  let generationTimer

  const selectedRoom = computed(
    () => layout.value.ruangan.find((room) => room.id === selectedId.value) || null,
  )
  const hasLayout = computed(() => layout.value.ruangan.length > 0)
  const totalArea = computed(() => {
    const width = toOptionalNumber(layout.value.kavling?.lebar)
    const length = toOptionalNumber(layout.value.kavling?.panjang)
    return width !== null && length !== null ? width * length : 0
  })

  function loadProject(project) {
    const savedLayout = project.layout_json
    const hasSavedLayout =
      savedLayout &&
      typeof savedLayout === 'object' &&
      savedLayout.kavling &&
      Array.isArray(savedLayout.ruangan)
    const width =
      toOptionalNumber(project.lot_width_m ?? project.width) ??
      toOptionalNumber(savedLayout?.kavling?.lebar)
    const length =
      toOptionalNumber(project.lot_depth_m ?? project.length) ??
      toOptionalNumber(savedLayout?.kavling?.panjang)
    const profile =
      project.occupant_profile_json && typeof project.occupant_profile_json === 'object'
        ? project.occupant_profile_json
        : {}
    const brief = project.brief_text || ''

    if (project.id) projectId.value = String(project.id)
    projectTitle.value = project.title || 'Project Baru'
    input.value = {
      ...createEmptyInput(),
      lebar: width,
      panjang: length,
      kamarTidur: toOptionalNumber(profile.bedrooms_stage1),
      kamarMandi: toOptionalNumber(profile.bathrooms_stage1),
      preferensi: brief,
      ...deriveFacilities(hasSavedLayout ? savedLayout : null, brief),
    }

    if (hasSavedLayout) {
      layout.value = structuredClone(savedLayout)
      selectedId.value = layout.value.ruangan[0]?.id || null
      assistantReply.value = layout.value.analisis_ruang || ''
      customPlan.value = layout.value.ruangan.length > 0
      return
    }

    layout.value = createEmptyLayout(width, length)
    selectedId.value = null
    assistantReply.value = ''
    customPlan.value = false
  }
  const builtArea = computed(() => sumRoomAreas((room) => !OUTDOOR_TYPES.has(room.tipe)))
  const gardenArea = computed(() => sumRoomAreas((room) => room.tipe === 'garden'))
  const kdb = computed(() => percentage(builtArea.value, totalArea.value))
  const unbuiltPercent = computed(() => Math.max(0, 100 - kdb.value))
  const greenAreaPercent = computed(() => percentage(gardenArea.value, totalArea.value))
  const ventilationOk = computed(
    () => unbuiltPercent.value >= 25 && (gardenArea.value > 0 || unbuiltPercent.value >= 35),
  )
  const roomCount = computed(
    () => layout.value.ruangan.filter((room) => !OUTDOOR_TYPES.has(room.tipe)).length,
  )

  function modelLabel(id) {
    return modelOptions.value.find((option) => option.id === id)?.label || id || 'Gemini'
  }

  function sumRoomAreas(predicate) {
    return layout.value.ruangan.filter(predicate).reduce((sum, room) => sum + room.w * room.l, 0)
  }

  function percentage(part, total) {
    return total > 0 ? Math.min(100, Math.round((part / total) * 100)) : 0
  }

  function showToast(message, duration = 3200) {
    window.clearTimeout(toastTimer)
    toast.value = message
    toastTimer = window.setTimeout(() => {
      toast.value = ''
    }, duration)
  }

  async function loadModelOptions() {
    try {
      const config = await fetchGeminiModels()

      if (Array.isArray(config?.options) && config.options.length) {
        modelOptions.value = config.options
      }

      const preferred = config?.defaultModel
      if (preferred && modelOptions.value.some((option) => option.id === preferred)) {
        selectedModel.value = preferred
      } else if (!modelOptions.value.some((option) => option.id === selectedModel.value)) {
        selectedModel.value = modelOptions.value[0]?.id || ''
      }
    } catch {
      // Tetap gunakan daftar model statis bila backend belum dapat dihubungi.
    }
  }

  function applyPreset(preset) {
    input.value = {
      ...createEmptyInput(),
      ...preset.input,
      ...deriveFacilities(preset.layout, preset.input.preferensi),
    }
    layout.value = structuredClone(preset.layout)
    selectedId.value =
      preset.layout.ruangan.find((room) => room.tipe === 'living')?.id ||
      preset.layout.ruangan[0]?.id ||
      null
    assistantReply.value = preset.layout.analisis_ruang
    customPlan.value = false
    showToast(`${preset.label} dimuat · berjalan sepenuhnya offline`)
  }

  function selectRoom(id) {
    selectedId.value = id
  }

  function applyBriefHints() {
    const text = String(input.value.preferensi || '').toLowerCase()
    const dimension = text.match(/(\d+(?:[.,]\d+)?)\s*(?:m)?\s*[x×]\s*(\d+(?:[.,]\d+)?)/)
    if (dimension) {
      if (toOptionalNumber(input.value.lebar) === null) {
        input.value.lebar = Number(dimension[1].replace(',', '.'))
      }
      if (toOptionalNumber(input.value.panjang) === null) {
        input.value.panjang = Number(dimension[2].replace(',', '.'))
      }
    }

    if (toOptionalNumber(input.value.kamarTidur) === null) {
      const match = text.match(/(\d+)\s*(?:kamar\s*tidur|kt\b)/)
      if (match) input.value.kamarTidur = Number(match[1])
    }
    if (toOptionalNumber(input.value.kamarMandi) === null) {
      const match = text.match(/(\d+)\s*(?:kamar\s*mandi|km\b)/)
      if (match) input.value.kamarMandi = Number(match[1])
    }

    const facilityKeywords = {
      ruangKeluarga: ['ruang keluarga', 'ruang tamu'],
      teras: ['teras'],
      garasi: ['garasi', 'carport'],
      mushola: ['mushola', 'musala'],
    }
    for (const [key, keywords] of Object.entries(facilityKeywords)) {
      if (keywords.some((keyword) => text.includes(keyword))) {
        input.value[key] = true
      }
    }
  }

  function validateStudioInput() {
    const lebar = toOptionalNumber(input.value.lebar)
    const panjang = toOptionalNumber(input.value.panjang)
    const kamarTidur = toOptionalNumber(input.value.kamarTidur)
    const kamarMandi = toOptionalNumber(input.value.kamarMandi)

    if (lebar === null || panjang === null) {
      return 'Isi ukuran lebar dan panjang kavling dulu di panel kiri, lalu kirim lagi ya.'
    }
    if (lebar < 4 || lebar > 20) {
      return 'Lebar kavling harus di antara 4–20 meter.'
    }
    if (panjang < 6 || panjang > 30) {
      return 'Panjang kavling harus di antara 6–30 meter.'
    }
    if (kamarTidur === null || !Number.isInteger(kamarTidur) || kamarTidur < 1 || kamarTidur > 5) {
      return 'Pilih jumlah kamar tidur dulu di panel kiri (1–5 kamar).'
    }
    if (kamarMandi === null || !Number.isInteger(kamarMandi) || kamarMandi < 1 || kamarMandi > 3) {
      return 'Pilih jumlah kamar mandi dulu di panel kiri (1–3 kamar).'
    }
    return ''
  }

  function buildProjectUpdates(nextLayout) {
    const width = Number(nextLayout.kavling?.lebar ?? input.value.lebar)
    const length = Number(nextLayout.kavling?.panjang ?? input.value.panjang)
    const rooms = Array.isArray(nextLayout.ruangan) ? nextLayout.ruangan : []
    const totalArea = width > 0 && length > 0 ? width * length : 0
    const builtArea = rooms
      .filter((room) => !OUTDOOR_TYPES.has(String(room.tipe || room.room_type || '').toLowerCase()))
      .reduce((sum, room) => sum + Number(room.w || 0) * Number(room.l || 0), 0)
    const computedKdb = totalArea > 0 ? Math.round((builtArea / totalArea) * 100) : 0
    const brief = String(input.value.preferensi || '').trim()
    const briefText = brief.slice(0, 3000)
    const preferensiLower = brief.toLowerCase()

    const updates = {
      lot_width_m: width,
      lot_depth_m: length,
      rooms_count: rooms.filter(
        (room) => !OUTDOOR_TYPES.has(String(room.tipe || room.room_type || '').toLowerCase()),
      ).length,
      layout_json: nextLayout,
      tag: `${width}×${length} m • ${rooms.length} ruang`,
      occupant_profile: {
        bedrooms_stage1: Number(input.value.kamarTidur),
        bathrooms_stage1: Number(input.value.kamarMandi),
        include_mushola: Boolean(input.value.mushola),
        has_car: Boolean(input.value.garasi),
        plan_stage2: /(2 lantai|lantai 2|rumah tumbuh|tumbuh)/.test(preferensiLower),
        elderly_friendly: /(lansia|kursi roda|orang tua)/.test(preferensiLower),
      },
    }

    if (brief) updates.brief_text = briefText
    if (computedKdb >= 10 && computedKdb <= 100) updates.kdb = computedKdb

    return updates
  }

  function buildGenerationPayload() {
    const facilities = []
    if (input.value.ruangKeluarga) facilities.push('ruang keluarga')
    if (input.value.teras) facilities.push('teras')
    if (input.value.garasi) facilities.push('garasi')
    if (input.value.mushola) facilities.push('mushola')

    const notes = []
    if (facilities.length) notes.push(`Fasilitas yang diinginkan: ${facilities.join(', ')}.`)
    if (!input.value.garasi) notes.push('Tanpa carport.')

    const basePreferensi = String(input.value.preferensi || '').trim()
    const preferensi = [basePreferensi, ...notes].filter(Boolean).join(' ').trim()

    return {
      lebar: Number(input.value.lebar),
      panjang: Number(input.value.panjang),
      kamarTidur: Number(input.value.kamarTidur),
      kamarMandi: Number(input.value.kamarMandi),
      preferensi,
    }
  }

  async function generate() {
    applyBriefHints()
    const validationMessage = validateStudioInput()
    if (validationMessage) {
      assistantReply.value = validationMessage
      showToast(validationMessage, 4000)
      return
    }

    window.clearInterval(generationTimer)
    elapsedSeconds.value = 0
    busy.value = true
    toast.value = ''
    generationTimer = window.setInterval(() => {
      elapsedSeconds.value += 1
    }, 1000)

    const requestedModel = selectedModel.value

    try {
      const currentLayout = JSON.parse(JSON.stringify(layout.value))
      const result = await requestLayout(buildGenerationPayload(), currentLayout, requestedModel)
      const nextLayout = result.layout
      layout.value = nextLayout
      selectedId.value = nextLayout.ruangan[0]?.id || null
      const baseReply =
        nextLayout.analisis_ruang ||
        'Layout baru sudah siap. Pilih ruang di inspector untuk melihat detailnya.'
      assistantReply.value = baseReply
      customPlan.value = true

      let saveNote = ''
      if (projectId.value) {
        try {
          await updateProject(projectId.value, buildProjectUpdates(nextLayout))
          saveNote = ' Denah sudah tersimpan ke proyek.'
        } catch (saveError) {
          saveNote = ` Denah berhasil dibuat, tetapi gagal disimpan ke proyek: ${
            saveError.message || 'terjadi kesalahan saat menyimpan.'
          }`
        }
      } else {
        saveNote = ' Denah berhasil dibuat, tetapi proyek belum terdeteksi untuk disimpan.'
      }
      assistantReply.value = `${baseReply}${saveNote}`

      const usedModel = result.model || requestedModel
      if (usedModel && usedModel !== requestedModel) {
        showToast(
          `Gemini ${modelLabel(requestedModel)} sedang padat; layout dibuat dengan ${modelLabel(usedModel)}.`,
          5000,
        )
      } else {
        showToast(`Layout AI berhasil dibuat dengan ${modelLabel(usedModel)}.`)
      }
    } catch (error) {
      const message = error.message.includes('Failed to fetch')
        ? 'Backend tidak terhubung. Pilih preset demo untuk melanjutkan.'
        : error.message
      assistantReply.value = message
      showToast(message, 5000)
    } finally {
      window.clearInterval(generationTimer)
      busy.value = false
    }
  }

  function exportCurrentPlan() {
    downloadPlan(layout.value)
    showToast('Data denah berhasil diunduh.')
  }

  onMounted(loadModelOptions)

  onBeforeUnmount(() => {
    window.clearTimeout(toastTimer)
    window.clearInterval(generationTimer)
  })

  return {
    input,
    layout,
    selectedId,
    selectedRoom,
    hasLayout,
    projectTitle,
    loadProject,
    busy,
    elapsedSeconds,
    toast,
    assistantReply,
    customPlan,
    modelOptions,
    selectedModel,
    totalArea,
    builtArea,
    gardenArea,
    kdb,
    greenAreaPercent,
    ventilationOk,
    roomCount,
    applyPreset,
    selectRoom,
    generate,
    exportCurrentPlan,
  }
}

import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { presets } from '../data/presets.js'
import { downloadPlan } from '../services/downloadPlan.js'
import { fetchGeminiModels, generateLayout as requestLayout } from '../services/layoutApi.js'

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

export function useStudio() {
  const input = ref({ ...presets[0].input })
  const layout = ref(structuredClone(presets[0].layout))
  const selectedId = ref('r2')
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
  const totalArea = computed(() => layout.value.kavling.lebar * layout.value.kavling.panjang)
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
    input.value = { ...preset.input }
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

  async function generate() {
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
      const result = await requestLayout(input.value, currentLayout, requestedModel)
      const nextLayout = result.layout
      layout.value = nextLayout
      selectedId.value = nextLayout.ruangan[0]?.id || null
      assistantReply.value =
        nextLayout.analisis_ruang ||
        'Layout baru sudah siap. Pilih ruang di inspector untuk melihat detailnya.'
      customPlan.value = true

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

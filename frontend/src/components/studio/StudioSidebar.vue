<script setup>
import { computed, ref } from 'vue'
import { Bath, BedDouble, ChevronDown, LoaderCircle, Map, Send, Sparkles } from 'lucide-vue-next'

const props = defineProps({
  input: { type: Object, required: true },
  presets: { type: Array, required: true },
  busy: { type: Boolean, default: false },
  elapsedSeconds: { type: Number, default: 0 },
  assistantReply: { type: String, default: '' },
  modelOptions: { type: Array, default: () => [] },
  selectedModel: { type: String, default: '' },
})
const emit = defineEmits(['update:input', 'update:selectedModel', 'generate', 'select-preset'])
const chatDraft = ref('')
const lastPrompt = ref('')

const facilityOptions = [
  { key: 'ruangKeluarga', label: 'Ruang keluarga' },
  { key: 'teras', label: 'Teras' },
  { key: 'garasi', label: 'Garasi' },
  { key: 'mushola', label: 'Mushola' },
]

const activeModelLabel = computed(
  () => props.modelOptions.find((option) => option.id === props.selectedModel)?.label || 'Gemini',
)

const lotAreaLabel = computed(() => {
  if (props.input.lebar === null || props.input.lebar === undefined) return '—'
  if (props.input.panjang === null || props.input.panjang === undefined) return '—'
  const width = Number(props.input.lebar)
  const length = Number(props.input.panjang)
  if (!Number.isFinite(width) || !Number.isFinite(length) || width <= 0 || length <= 0) return '—'
  return `${(width * length).toFixed(0)} m²`
})

function updateModel(event) {
  emit('update:selectedModel', event.target.value)
}

function selectPreset(preset) {
  chatDraft.value = preset.input.preferensi
  lastPrompt.value = `Saya tertarik dengan ${preset.label}.`
  emit('select-preset', preset)
}

function sendPrompt() {
  const prompt = chatDraft.value.trim()
  if (!prompt || props.busy) return

  lastPrompt.value = prompt
  emit('update:input', { ...props.input, preferensi: prompt })
  chatDraft.value = ''
  emit('generate')
}

function updateField(field, event) {
  const target = event.target
  if (target.type === 'number' || field === 'kamarTidur' || field === 'kamarMandi') {
    const value = target.value === '' ? null : Number(target.value)
    emit('update:input', { ...props.input, [field]: value })
    return
  }
  emit('update:input', { ...props.input, [field]: target.value })
}

function updateCheckbox(field, event) {
  emit('update:input', { ...props.input, [field]: event.target.checked })
}
</script>

<template>
  <aside
    class="flex h-full min-h-0 flex-col overflow-hidden rounded-2xl border border-studio-surface/60 bg-studio-surface/75 p-4 backdrop-blur-xl shadow-md shadow-studio-accent/5"
  >
    <header class="shrink-0 border-b border-studio-line pb-3">
      <p class="mb-1 text-[10px] font-semibold tracking-[0.12em] text-studio-accent">
        CHAT DENGAN ARCHI AI
      </p>
      <p class="mt-1 text-[11px] leading-4 text-studio-muted">Ceritakan rumah yang kamu impikan.</p>
    </header>

    <div
      class="chat-scroll flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto py-3 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
    >
      <div class="flex items-start gap-2">
        <span
          class="grid size-7 shrink-0 place-items-center rounded-lg bg-studio-accent/10 text-studio-accent"
          ><Sparkles :size="14" :stroke-width="1.75"
        /></span>
        <div
          class="rounded-xl rounded-tl-sm border border-studio-line bg-studio-surface/90 px-3 py-2.5"
        >
          <p class="text-[11px] leading-4 text-studio-muted">
            Hai! Saya bantu buat denah. Pilih contoh cepat atau isi detail kavlingmu.
          </p>
          <div class="mt-2 flex flex-wrap gap-1.5">
            <button
              v-for="preset in presets"
              :key="preset.id"
              class="rounded-full border border-studio-line bg-studio-tint px-2 py-1 text-[9px] font-semibold text-studio-accent transition hover:border-studio-accent/40 hover:bg-studio-accent/10"
              @click="selectPreset(preset)"
            >
              {{
                preset.id === 'compact'
                  ? 'Tipe 36'
                  : preset.id === 'family'
                    ? 'Keluarga'
                    : 'Memanjang'
              }}
            </button>
          </div>
        </div>
      </div>

      <section
        class="ml-9 rounded-xl border border-studio-surface/80 bg-studio-surface/80 p-3 shadow-sm shadow-studio-accent/5"
      >
        <div
          class="mb-2.5 flex items-center gap-2 text-[10px] font-semibold tracking-[0.06em] text-studio-ink/80"
        >
          <span
            class="grid size-5 place-items-center rounded-full bg-studio-accent/10 text-[9px] text-studio-accent"
            >01</span
          >
          UKURAN KAVLING
        </div>
        <div class="grid grid-cols-[minmax(0,1fr)_16px_minmax(0,1fr)] items-end gap-1.5">
          <label class="min-w-0">
            <span class="mb-1 block text-[9px] text-studio-muted/70">Lebar</span>
            <div
              class="flex h-9 min-w-0 items-center rounded-lg border border-studio-line bg-studio-tint px-2.5"
            >
              <input
                class="min-w-0 w-0 flex-1 bg-transparent pr-1 text-[12px] font-semibold tabular-nums text-studio-ink outline-none placeholder:text-studio-muted/50"
                :value="input.lebar ?? ''"
                type="number"
                min="4"
                max="20"
                step="0.5"
                placeholder="6"
                @input="updateField('lebar', $event)"
              />
              <small class="shrink-0 text-[10px] text-studio-muted/70">m</small>
            </div>
          </label>
          <span class="pb-2.5 text-center text-[11px] text-studio-muted/70">×</span>
          <label class="min-w-0">
            <span class="mb-1 block text-[9px] text-studio-muted/70">Panjang</span>
            <div
              class="flex h-9 min-w-0 items-center rounded-lg border border-studio-line bg-studio-tint px-2.5"
            >
              <input
                class="min-w-0 w-0 flex-1 bg-transparent pr-1 text-[12px] font-semibold tabular-nums text-studio-ink outline-none placeholder:text-studio-muted/50"
                :value="input.panjang ?? ''"
                type="number"
                min="6"
                max="30"
                step="0.5"
                placeholder="10"
                @input="updateField('panjang', $event)"
              />
              <small class="shrink-0 text-[10px] text-studio-muted/70">m</small>
            </div>
          </label>
        </div>
        <div
          class="mt-2 flex items-center rounded-lg bg-studio-tint px-2.5 py-1.5 text-[9px] text-studio-muted"
        >
          <Map :size="12" :stroke-width="1.75" class="mr-1.5 text-studio-accent" /> Luas lahan
          <strong class="ml-auto text-[11px] tabular-nums text-studio-ink">{{
            lotAreaLabel
          }}</strong>
        </div>
      </section>

      <section
        class="ml-9 rounded-xl border border-studio-surface/80 bg-studio-surface/80 p-3 shadow-sm shadow-studio-accent/5"
      >
        <div
          class="mb-2.5 flex items-center gap-2 text-[10px] font-semibold tracking-[0.06em] text-studio-ink/80"
        >
          <span
            class="grid size-5 place-items-center rounded-full bg-studio-accent/10 text-[9px] text-studio-accent"
            >02</span
          >
          KEBUTUHAN RUANG
        </div>
        <label class="mb-2 block">
          <span class="mb-1 block text-[9px] text-studio-muted/70">Kamar tidur</span>
          <div
            class="flex h-9 items-center rounded-lg border border-studio-line bg-studio-tint px-2.5"
          >
            <BedDouble :size="13" :stroke-width="1.75" class="mr-2 text-studio-accent" />
            <select
              class="min-w-0 flex-1 appearance-none bg-transparent text-[11px] font-medium text-studio-ink outline-none"
              :value="input.kamarTidur ?? ''"
              @change="updateField('kamarTidur', $event)"
            >
              <option value="" disabled>Belum ditentukan</option>
              <option v-for="n in 5" :key="n" :value="n">{{ n }} kamar</option>
            </select>
            <ChevronDown :size="13" :stroke-width="1.75" class="text-studio-muted/70" />
          </div>
        </label>
        <label class="block">
          <span class="mb-1 block text-[9px] text-studio-muted/70">Kamar mandi</span>
          <div
            class="flex h-9 items-center rounded-lg border border-studio-line bg-studio-tint px-2.5"
          >
            <Bath :size="13" :stroke-width="1.75" class="mr-2 text-studio-accent" />
            <select
              class="min-w-0 flex-1 appearance-none bg-transparent text-[11px] font-medium text-studio-ink outline-none"
              :value="input.kamarMandi ?? ''"
              @change="updateField('kamarMandi', $event)"
            >
              <option value="" disabled>Belum ditentukan</option>
              <option v-for="n in 3" :key="n" :value="n">{{ n }} kamar mandi</option>
            </select>
            <ChevronDown :size="13" :stroke-width="1.75" class="text-studio-muted/70" />
          </div>
        </label>

        <fieldset class="mt-3 border-t border-studio-line pt-2.5">
          <legend class="text-[9px] text-studio-muted/70">Fasilitas tambahan</legend>
          <div class="mt-2 grid grid-cols-2 gap-1.5">
            <label
              v-for="item in facilityOptions"
              :key="item.key"
              class="flex cursor-pointer items-center gap-2 rounded-lg border border-studio-line bg-studio-tint px-2 py-1.5 text-[10px] font-medium text-studio-ink/80 transition hover:border-studio-accent/40"
            >
              <input
                type="checkbox"
                class="size-3.5 shrink-0 accent-studio-accent"
                :checked="Boolean(input[item.key])"
                :disabled="busy"
                @change="updateCheckbox(item.key, $event)"
              />
              <span>{{ item.label }}</span>
            </label>
          </div>
        </fieldset>
      </section>

      <div
        v-if="lastPrompt"
        class="ml-auto max-w-[88%] rounded-xl rounded-tr-sm bg-studio-accent/10 px-3 py-2 text-[11px] leading-4 text-studio-accent"
      >
        {{ lastPrompt }}
      </div>
      <div v-if="busy" class="flex items-start gap-2 text-[10px] text-studio-muted">
        <span
          class="grid size-7 shrink-0 place-items-center rounded-lg bg-studio-accent/10 text-studio-accent"
        >
          <LoaderCircle :size="14" :stroke-width="1.75" class="animate-spin" />
        </span>
        <div class="flex min-w-0 flex-col gap-1">
          <strong class="text-[10px] font-semibold text-studio-ink/80"
            >Menghubungi {{ activeModelLabel }}</strong
          >
          <small class="text-[9px] text-studio-muted/70"
            >Sedang menyusun denah · {{ elapsedSeconds }} dtk</small
          >
          <small v-if="elapsedSeconds >= 15" class="text-[9px] text-amber-700"
            >Gemini mungkin sedang padat; proses masih berlangsung.</small
          >
        </div>
      </div>
      <div v-else-if="assistantReply" class="flex items-start gap-2">
        <span
          class="grid size-7 shrink-0 place-items-center rounded-lg bg-studio-accent/10 text-studio-accent"
        >
          <Sparkles :size="14" :stroke-width="1.75" />
        </span>
        <p
          class="rounded-xl rounded-tl-sm border border-studio-line bg-studio-surface/90 px-3 py-2.5 text-[11px] leading-4 text-studio-ink/80"
        >
          {{ assistantReply }}
        </p>
      </div>
    </div>

    <footer class="shrink-0 border-t border-studio-line pt-3">
      <form
        class="flex items-center gap-2 rounded-xl border border-studio-line bg-studio-surface/80 p-1.5 shadow-sm shadow-studio-accent/5 backdrop-blur-md"
        @submit.prevent="sendPrompt"
      >
        <input
          v-model="chatDraft"
          class="min-w-0 flex-1 bg-transparent px-2 text-[12px] text-studio-ink/85 outline-none placeholder:text-studio-muted/70"
          type="text"
          placeholder="Tulis preferensi rumah..."
          :disabled="busy"
          aria-label="Tulis preferensi rumah"
        />
        <button
          class="grid size-9 shrink-0 place-items-center rounded-lg bg-studio-accent text-studio-surface transition hover:bg-studio-accent-hover disabled:cursor-not-allowed disabled:opacity-50"
          type="submit"
          title="Kirim preferensi dan generate denah"
          aria-label="Kirim"
          :disabled="busy || !chatDraft.trim()"
        >
          <LoaderCircle v-if="busy" :size="16" :stroke-width="1.75" class="animate-spin" />
          <Send v-else :size="16" :stroke-width="1.75" />
        </button>
      </form>
      <label
        class="mt-2 flex items-center gap-2 rounded-lg border border-studio-line bg-studio-tint px-2.5 py-1.5"
        title="Pilih model Gemini untuk generate denah"
      >
        <Sparkles :size="12" :stroke-width="1.75" class="shrink-0 text-studio-accent" />
        <span
          class="shrink-0 text-[9px] font-semibold uppercase tracking-[0.08em] text-studio-muted/70"
          >Model</span
        >
        <select
          class="min-w-0 flex-1 appearance-none bg-transparent text-right text-[10px] font-semibold text-studio-ink/80 outline-none disabled:opacity-60"
          :value="selectedModel"
          :disabled="busy"
          aria-label="Pilih model Gemini"
          @change="updateModel"
        >
          <option v-for="option in modelOptions" :key="option.id" :value="option.id">
            {{ option.label }}
          </option>
        </select>
        <ChevronDown :size="12" :stroke-width="1.75" class="shrink-0 text-studio-muted/70" />
      </label>
      <div
        class="mt-2 flex items-center justify-center gap-1.5 text-[8px] font-semibold tracking-wider text-studio-muted/70"
      >
        <span class="size-1.5 rounded-full bg-emerald-500"></span> GOOGLE AI STUDIO <span>·</span>
        {{ activeModelLabel.toUpperCase() }}
      </div>
    </footer>
  </aside>
</template>

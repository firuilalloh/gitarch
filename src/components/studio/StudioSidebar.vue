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

const activeModelLabel = computed(
  () => props.modelOptions.find((option) => option.id === props.selectedModel)?.label || 'Gemini',
)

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
  const value = event.target.type === 'number' ? Number(event.target.value) : event.target.value
  emit('update:input', { ...props.input, [field]: value })
}
</script>

<template>
  <aside
    class="flex h-full min-h-0 flex-col overflow-hidden rounded-2xl border border-white/60 bg-white/75 p-4 backdrop-blur-xl shadow-[0_8px_32px_0_rgba(99,102,241,0.06)]"
  >
    <header class="shrink-0 border-b border-[#EEF0F5] pb-3">
      <p class="mb-1 text-[10px] font-semibold tracking-[0.12em] text-studio-accent">
        CHAT DENGAN ARCHI AI
      </p>
      <p class="mt-1 text-[11px] leading-4 text-studio-muted">Ceritakan rumah yang kamu impikan.</p>
    </header>

    <div
      class="chat-scroll flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto py-3 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
    >
      <div class="flex items-start gap-2">
        <span class="grid size-7 shrink-0 place-items-center rounded-lg bg-[#EDEBFB] text-studio-accent"
          ><Sparkles :size="14" :stroke-width="1.75"
        /></span>
        <div class="rounded-xl rounded-tl-sm border border-[#E4E6F0] bg-white/90 px-3 py-2.5">
          <p class="text-[11px] leading-4 text-studio-muted">
            Hai! Saya bantu buat denah. Pilih contoh cepat atau isi detail kavlingmu.
          </p>
          <div class="mt-2 flex flex-wrap gap-1.5">
            <button
              v-for="preset in presets"
              :key="preset.id"
              class="rounded-full border border-studio-line bg-[#F6F7FC] px-2 py-1 text-[9px] font-semibold text-studio-accent transition hover:border-[#C9C4F5] hover:bg-[#EDEBFB]"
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
        class="ml-9 rounded-xl border border-white/80 bg-white/80 p-3 shadow-[0_4px_16px_rgba(99,102,241,0.045)]"
      >
        <div
          class="mb-2.5 flex items-center gap-2 text-[10px] font-semibold tracking-[0.06em] text-[#4B5563]"
        >
          <span
            class="grid size-5 place-items-center rounded-full bg-[#EDEBFB] text-[9px] text-studio-accent"
            >01</span
          >
          UKURAN KAVLING
        </div>
        <div class="grid grid-cols-[minmax(0,1fr)_16px_minmax(0,1fr)] items-end gap-1.5">
          <label class="min-w-0">
            <span class="mb-1 block text-[9px] text-[#9CA3AF]">Lebar</span>
            <div
              class="flex h-9 min-w-0 items-center rounded-lg border border-[#E4E6F0] bg-[#F6F7FC] px-2.5"
            >
              <input
                class="min-w-0 w-0 flex-1 bg-transparent pr-1 text-[12px] font-semibold tabular-nums text-[#1E1B4B] outline-none"
                :value="input.lebar"
                type="number"
                min="3"
                max="30"
                step="0.5"
                @input="updateField('lebar', $event)"
              />
              <small class="shrink-0 text-[10px] text-[#9CA3AF]">m</small>
            </div>
          </label>
          <span class="pb-2.5 text-center text-[11px] text-[#9CA3AF]">×</span>
          <label class="min-w-0">
            <span class="mb-1 block text-[9px] text-[#9CA3AF]">Panjang</span>
            <div
              class="flex h-9 min-w-0 items-center rounded-lg border border-[#E4E6F0] bg-[#F6F7FC] px-2.5"
            >
              <input
                class="min-w-0 w-0 flex-1 bg-transparent pr-1 text-[12px] font-semibold tabular-nums text-[#1E1B4B] outline-none"
                :value="input.panjang"
                type="number"
                min="5"
                max="50"
                step="0.5"
                @input="updateField('panjang', $event)"
              />
              <small class="shrink-0 text-[10px] text-[#9CA3AF]">m</small>
            </div>
          </label>
        </div>
        <div
          class="mt-2 flex items-center rounded-lg bg-[#F6F7FC] px-2.5 py-1.5 text-[9px] text-studio-muted"
        >
          <Map :size="12" :stroke-width="1.75" class="mr-1.5 text-studio-accent" /> Luas lahan
          <strong class="ml-auto text-[11px] tabular-nums text-studio-ink"
            >{{ (Number(input.lebar) * Number(input.panjang) || 0).toFixed(0) }} m²</strong
          >
        </div>
      </section>

      <section
        class="ml-9 rounded-xl border border-white/80 bg-white/80 p-3 shadow-[0_4px_16px_rgba(99,102,241,0.045)]"
      >
        <div
          class="mb-2.5 flex items-center gap-2 text-[10px] font-semibold tracking-[0.06em] text-[#4B5563]"
        >
          <span
            class="grid size-5 place-items-center rounded-full bg-[#EDEBFB] text-[9px] text-studio-accent"
            >02</span
          >
          KEBUTUHAN RUANG
        </div>
        <label class="mb-2 block">
          <span class="mb-1 block text-[9px] text-[#9CA3AF]">Kamar tidur</span>
          <div class="flex h-9 items-center rounded-lg border border-[#E4E6F0] bg-[#F6F7FC] px-2.5">
            <BedDouble :size="13" :stroke-width="1.75" class="mr-2 text-studio-accent" />
            <select
              class="min-w-0 flex-1 appearance-none bg-transparent text-[11px] font-medium text-studio-ink outline-none"
              :value="input.kamarTidur"
              @change="updateField('kamarTidur', $event)"
            >
              <option v-for="n in 6" :key="n" :value="n">{{ n }} kamar</option>
            </select>
            <ChevronDown :size="13" :stroke-width="1.75" class="text-[#9CA3AF]" />
          </div>
        </label>
        <label class="block">
          <span class="mb-1 block text-[9px] text-[#9CA3AF]">Kamar mandi</span>
          <div class="flex h-9 items-center rounded-lg border border-[#E4E6F0] bg-[#F6F7FC] px-2.5">
            <Bath :size="13" :stroke-width="1.75" class="mr-2 text-studio-accent" />
            <select
              class="min-w-0 flex-1 appearance-none bg-transparent text-[11px] font-medium text-studio-ink outline-none"
              :value="input.kamarMandi"
              @change="updateField('kamarMandi', $event)"
            >
              <option v-for="n in 4" :key="n" :value="n">{{ n }} kamar mandi</option>
            </select>
            <ChevronDown :size="13" :stroke-width="1.75" class="text-[#9CA3AF]" />
          </div>
        </label>
      </section>

      <div
        v-if="lastPrompt"
        class="ml-auto max-w-[88%] rounded-xl rounded-tr-sm bg-[#EDEBFB] px-3 py-2 text-[11px] leading-4 text-[#4F46E5]"
      >
        {{ lastPrompt }}
      </div>
      <div v-if="busy" class="flex items-start gap-2 text-[10px] text-[#6B7280]">
        <span
          class="grid size-7 shrink-0 place-items-center rounded-lg bg-[#EDEBFB] text-[#6D67E4]"
        >
          <LoaderCircle :size="14" :stroke-width="1.75" class="animate-spin" />
        </span>
        <div class="flex min-w-0 flex-col gap-1">
          <strong class="text-[10px] font-semibold text-[#4B5563]"
            >Menghubungi {{ activeModelLabel }}</strong
          >
          <small class="text-[9px] text-[#9CA3AF]"
            >Sedang menyusun denah · {{ elapsedSeconds }} dtk</small
          >
          <small v-if="elapsedSeconds >= 15" class="text-[9px] text-[#8B6B35]"
            >Gemini mungkin sedang padat; proses masih berlangsung.</small
          >
        </div>
      </div>
      <div v-else-if="assistantReply" class="flex items-start gap-2">
        <span
          class="grid size-7 shrink-0 place-items-center rounded-lg bg-[#EDEBFB] text-[#6D67E4]"
        >
          <Sparkles :size="14" :stroke-width="1.75" />
        </span>
        <p
          class="rounded-xl rounded-tl-sm border border-[#E4E6F0] bg-white/90 px-3 py-2.5 text-[11px] leading-4 text-[#4B5563]"
        >
          {{ assistantReply }}
        </p>
      </div>
    </div>

    <footer class="shrink-0 border-t border-[#E8EAF1] pt-3">
      <form
        class="flex items-center gap-2 rounded-xl border border-[#E4E6F0] bg-white/80 p-1.5 shadow-[0_4px_16px_rgba(99,102,241,0.06)] backdrop-blur-md"
        @submit.prevent="sendPrompt"
      >
        <input
          v-model="chatDraft"
          class="min-w-0 flex-1 bg-transparent px-2 text-[12px] text-[#374151] outline-none placeholder:text-[#9CA3AF]"
          type="text"
          placeholder="Tulis preferensi rumah..."
          :disabled="busy"
          aria-label="Tulis preferensi rumah"
        />
        <button
          class="grid size-9 shrink-0 place-items-center rounded-lg bg-[#6D67E4] text-white transition hover:bg-[#5B55D6] disabled:cursor-not-allowed disabled:opacity-50"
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
        class="mt-2 flex items-center gap-2 rounded-lg border border-[#E4E6F0] bg-[#F6F7FC] px-2.5 py-1.5"
        title="Pilih model Gemini untuk generate denah"
      >
        <Sparkles :size="12" :stroke-width="1.75" class="shrink-0 text-[#6D67E4]" />
        <span class="shrink-0 text-[9px] font-semibold uppercase tracking-[0.08em] text-[#9CA3AF]"
          >Model</span
        >
        <select
          class="min-w-0 flex-1 appearance-none bg-transparent text-right text-[10px] font-semibold text-[#4B5563] outline-none disabled:opacity-60"
          :value="selectedModel"
          :disabled="busy"
          aria-label="Pilih model Gemini"
          @change="updateModel"
        >
          <option v-for="option in modelOptions" :key="option.id" :value="option.id">
            {{ option.label }}
          </option>
        </select>
        <ChevronDown :size="12" :stroke-width="1.75" class="shrink-0 text-[#9CA3AF]" />
      </label>
      <div
        class="mt-2 flex items-center justify-center gap-1.5 text-[8px] font-semibold tracking-wider text-[#9CA3AF]"
      >
        <span class="size-1.5 rounded-full bg-[#22C55E]"></span> GOOGLE AI STUDIO <span>·</span>
        {{ activeModelLabel.toUpperCase() }}
      </div>
    </footer>
  </aside>
</template>

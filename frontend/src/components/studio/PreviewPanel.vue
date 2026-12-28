<script setup>
import { computed, defineAsyncComponent, ref } from 'vue'
import { ArrowDownToLine, Map, Rotate3D } from 'lucide-vue-next'
import FloorPlan2D from './FloorPlan2D.vue'

const Scene3D = defineAsyncComponent(() => import('./Scene3D.vue'))
const mode = ref('2d')
const showDimensions = ref(true)

const props = defineProps({
  layout: { type: Object, required: true },
  selectedId: { type: String, default: null },
  xray: Boolean,
  roof: Boolean,
  loading: Boolean,
  error: { type: String, default: '' },
})
const emit = defineEmits(['select-room', 'toggle-xray', 'toggle-roof', 'export'])

const hasRooms = computed(() => {
  const rooms = props.layout?.ruangan
  return Array.isArray(rooms) && rooms.length > 0
})
</script>

<template>
  <section
    class="flex min-h-0 flex-1 flex-col overflow-hidden rounded-2xl border border-studio-surface/60 bg-studio-surface/75 backdrop-blur-xl shadow-md shadow-studio-accent/5"
  >
    <header class="flex h-14 shrink-0 items-center justify-between px-3">
      <nav class="flex h-10 items-center rounded-xl bg-studio-tint p-1" aria-label="Mode preview">
        <button
          class="flex h-8 items-center gap-2 rounded-lg px-3 text-[11px] font-semibold transition"
          :class="
            mode === '2d'
              ? 'bg-studio-surface text-studio-ink shadow-sm shadow-studio-accent/10'
              : 'text-studio-muted/70'
          "
          @click="mode = '2d'"
        >
          <Map :size="14" :stroke-width="1.75" /> Denah 2D
        </button>
        <button
          class="flex h-8 items-center gap-2 rounded-lg px-3 text-[11px] font-semibold transition"
          :class="
            mode === '3d'
              ? 'bg-studio-surface text-studio-ink shadow-sm shadow-studio-accent/10'
              : 'text-studio-muted/70'
          "
          @click="mode = '3d'"
        >
          <Rotate3D :size="14" :stroke-width="1.75" /> Preview 3D
        </button>
      </nav>

      <div class="flex items-center gap-3">
        <template v-if="mode === '3d'">
          <button
            class="text-[10px] font-semibold uppercase tracking-wider transition"
            :class="showDimensions ? 'text-studio-accent' : 'text-studio-muted/70'"
            :aria-pressed="showDimensions"
            @click="showDimensions = !showDimensions"
          >
            DIMENSI
          </button>
          <button
            class="flex items-center gap-2 text-[10px] font-semibold text-studio-muted"
            :class="{ 'text-studio-accent': xray }"
            :aria-pressed="xray"
            @click="emit('toggle-xray')"
          >
            <span
              class="h-5 w-9 rounded-full p-0.5 transition"
              :class="xray ? 'bg-studio-accent' : 'bg-studio-line'"
              ><span
                class="block size-4 rounded-full bg-studio-surface shadow-sm transition"
                :class="xray ? 'translate-x-4' : ''"
              ></span></span
            >X-Ray
          </button>
          <button
            class="flex items-center gap-2 text-[10px] font-semibold text-studio-muted"
            :class="{ 'text-studio-accent': roof }"
            :aria-pressed="roof"
            @click="emit('toggle-roof')"
          >
            <span
              class="h-5 w-9 rounded-full p-0.5 transition"
              :class="roof ? 'bg-studio-accent' : 'bg-studio-line'"
              ><span
                class="block size-4 rounded-full bg-studio-surface shadow-sm transition"
                :class="roof ? 'translate-x-4' : ''"
              ></span></span
            >Atap
          </button>
        </template>
        <button
          class="grid size-8 place-items-center rounded-lg border border-studio-line text-studio-muted"
          title="Download denah"
          @click="emit('export')"
        >
          <ArrowDownToLine :size="15" :stroke-width="1.75" />
        </button>
      </div>
    </header>

    <div
      class="relative mx-3 min-h-0 flex-1 overflow-hidden rounded-xl border border-studio-line bg-studio-tint"
    >
      <FloorPlan2D
        v-if="mode === '2d' && hasRooms"
        :layout="layout"
        :selected-id="selectedId"
        @select="emit('select-room', $event)"
      />
      <Scene3D
        v-else-if="mode === '3d' && hasRooms"
        :layout="layout"
        :selected-id="selectedId"
        :show-dimensions="showDimensions"
        :xray="xray"
        :roof="roof"
      />
      <div
        v-else-if="loading"
        class="flex h-full flex-col items-center justify-center p-8 text-center"
        aria-live="polite"
      >
        <p class="text-sm text-studio-muted">Memuat project...</p>
      </div>
      <div
        v-else-if="error"
        class="flex h-full flex-col items-center justify-center p-8 text-center"
        aria-live="polite"
      >
        <p class="max-w-sm text-sm text-red-600">{{ error }}</p>
      </div>
      <div
        v-else
        class="flex h-full flex-col items-center justify-center p-8 text-center"
        aria-live="polite"
      >
        <h1 class="text-lg font-semibold text-studio-ink">Denah rumah masih kosong</h1>
        <p class="mt-2 max-w-sm text-sm leading-6 text-studio-muted">
          Ceritakan kebutuhan rumahmu di Archi AI. Denah 2D dan pratinjau 3D akan muncul setelah
          kamu membuat rancangan.
        </p>
      </div>
      <div
        v-if="hasRooms"
        class="absolute left-3 top-3 flex items-center gap-2 rounded-lg border border-studio-line bg-studio-surface/95 px-2.5 py-1.5 text-[9px] font-medium text-studio-muted shadow-sm"
      >
        <span class="size-1.5 rounded-full bg-emerald-500"></span>{{ layout.kavling.lebar }} ×
        {{ layout.kavling.panjang }} m <span class="text-studio-line">•</span
        >{{ mode === '2d' ? 'Pilih ruang untuk detail' : 'Seret untuk rotasi • Gulir untuk zoom' }}
      </div>
    </div>

    <footer
      class="flex h-10 shrink-0 items-center justify-between px-4 text-[9px] font-semibold uppercase tracking-wider text-studio-muted/70"
    >
      <div class="flex items-center gap-4">
        <span class="flex items-center gap-1.5"
          ><i class="size-2 rounded-full bg-violet-400"></i>Ruang tertutup</span
        >
        <span class="flex items-center gap-1.5"
          ><i class="size-2 rounded-full bg-blue-400"></i>Area terbuka</span
        >
        <span class="flex items-center gap-1.5"
          ><i class="size-2 rounded-full bg-emerald-500"></i>Taman</span
        >
      </div>
      <span
        >{{ mode === '2d' ? 'Grid 0.5 m' : 'Dimensi ruang aktif' }}
        <b class="px-2 text-studio-line">/</b> Ukuran dalam meter</span
      >
    </footer>
  </section>
</template>

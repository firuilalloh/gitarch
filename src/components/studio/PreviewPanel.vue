<script setup>
import { defineAsyncComponent, ref } from 'vue'
import { ArrowDownToLine, Map, Rotate3D } from 'lucide-vue-next'
import FloorPlan2D from './FloorPlan2D.vue'

const Scene3D = defineAsyncComponent(() => import('./Scene3D.vue'))
const mode = ref('2d')
const showDimensions = ref(true)

defineProps({
  layout: { type: Object, required: true },
  selectedId: { type: String, default: null },
  xray: Boolean,
  roof: Boolean,
})
const emit = defineEmits(['select-room', 'toggle-xray', 'toggle-roof', 'export'])
</script>

<template>
  <section
    class="flex min-h-0 flex-1 flex-col overflow-hidden rounded-2xl border border-white/60 bg-white/75 backdrop-blur-xl shadow-[0_8px_32px_0_rgba(99,102,241,0.06)]"
  >
    <header class="flex h-14 shrink-0 items-center justify-between px-3">
      <nav class="flex h-10 items-center rounded-xl bg-[#F6F7FC] p-1" aria-label="Mode preview">
        <button
          class="flex h-8 items-center gap-2 rounded-lg px-3 text-[11px] font-semibold transition"
          :class="
            mode === '2d'
              ? 'bg-white text-[#1E1B4B] shadow-[0_2px_8px_rgba(99,102,241,0.10)]'
              : 'text-[#9CA3AF]'
          "
          @click="mode = '2d'"
        >
          <Map :size="14" :stroke-width="1.75" /> Denah 2D
        </button>
        <button
          class="flex h-8 items-center gap-2 rounded-lg px-3 text-[11px] font-semibold transition"
          :class="
            mode === '3d'
              ? 'bg-white text-[#1E1B4B] shadow-[0_2px_8px_rgba(99,102,241,0.10)]'
              : 'text-[#9CA3AF]'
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
            :class="showDimensions ? 'text-[#6D67E4]' : 'text-[#9CA3AF]'"
            :aria-pressed="showDimensions"
            @click="showDimensions = !showDimensions"
          >
            DIMENSI
          </button>
          <button
            class="flex items-center gap-2 text-[10px] font-semibold text-[#6B7280]"
            :class="{ 'text-[#6D67E4]': xray }"
            :aria-pressed="xray"
            @click="emit('toggle-xray')"
          >
            <span
              class="h-5 w-9 rounded-full p-0.5 transition"
              :class="xray ? 'bg-[#6D67E4]' : 'bg-[#E4E6F0]'"
              ><span
                class="block size-4 rounded-full bg-white shadow-sm transition"
                :class="xray ? 'translate-x-4' : ''"
              ></span></span
            >X-Ray
          </button>
          <button
            class="flex items-center gap-2 text-[10px] font-semibold text-[#6B7280]"
            :class="{ 'text-[#6D67E4]': roof }"
            :aria-pressed="roof"
            @click="emit('toggle-roof')"
          >
            <span
              class="h-5 w-9 rounded-full p-0.5 transition"
              :class="roof ? 'bg-[#6D67E4]' : 'bg-[#E4E6F0]'"
              ><span
                class="block size-4 rounded-full bg-white shadow-sm transition"
                :class="roof ? 'translate-x-4' : ''"
              ></span></span
            >Atap
          </button>
        </template>
        <button
          class="grid size-8 place-items-center rounded-lg border border-[#E4E6F0] text-[#6B7280]"
          title="Download denah"
          @click="emit('export')"
        >
          <ArrowDownToLine :size="15" :stroke-width="1.75" />
        </button>
      </div>
    </header>

    <div
      class="relative mx-3 min-h-0 flex-1 overflow-hidden rounded-xl border border-[#ECEEF5] bg-[#F7F8FC]"
    >
      <FloorPlan2D
        v-if="mode === '2d'"
        :layout="layout"
        :selected-id="selectedId"
        @select="emit('select-room', $event)"
      />
      <Scene3D
        v-else
        :layout="layout"
        :selected-id="selectedId"
        :show-dimensions="showDimensions"
        :xray="xray"
        :roof="roof"
      />
      <div
        class="absolute left-3 top-3 flex items-center gap-2 rounded-lg border border-[#E4E6F0] bg-white/95 px-2.5 py-1.5 text-[9px] font-medium text-[#6B7280] shadow-sm"
      >
        <span class="size-1.5 rounded-full bg-[#22C55E]"></span>{{ layout.kavling.lebar }} ×
        {{ layout.kavling.panjang }} m <span class="text-[#D1D5DB]">•</span
        >{{ mode === '2d' ? 'Pilih ruang untuk detail' : 'Seret untuk rotasi • Gulir untuk zoom' }}
      </div>
    </div>

    <footer
      class="flex h-10 shrink-0 items-center justify-between px-4 text-[9px] font-semibold uppercase tracking-wider text-[#9CA3AF]"
    >
      <div class="flex items-center gap-4">
        <span class="flex items-center gap-1.5"
          ><i class="size-2 rounded-full bg-[#A78BFA]"></i>Ruang tertutup</span
        >
        <span class="flex items-center gap-1.5"
          ><i class="size-2 rounded-full bg-[#86A5E8]"></i>Area terbuka</span
        >
        <span class="flex items-center gap-1.5"
          ><i class="size-2 rounded-full bg-[#22C55E]"></i>Taman</span
        >
      </div>
      <span
        >{{ mode === '2d' ? 'Grid 0.5 m' : 'Dimensi ruang aktif' }}
        <b class="px-2 text-[#D1D5DB]">/</b> Ukuran dalam meter</span
      >
    </footer>
  </section>
</template>

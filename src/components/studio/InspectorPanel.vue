<script setup>
import { Check, Sun, Wind } from 'lucide-vue-next'
import RoomInspector from './RoomInspector.vue'

defineProps({
  selected: { type: Object, default: null },
  rooms: { type: Array, required: true },
  kdb: { type: Number, required: true },
  greenAreaPercent: { type: Number, required: true },
  ventilationOk: { type: Boolean, required: true },
  hasGarden: { type: Boolean, required: true },
})
defineEmits(['select-room'])
</script>

<template>
  <aside class="flex h-full min-h-0 flex-col gap-4">
    <RoomInspector
      :selected="selected"
      :rooms="rooms"
      @select-room="$emit('select-room', $event)"
    />
    <section
      class="flex-1 rounded-2xl border border-white/60 bg-white/75 p-4 backdrop-blur-xl shadow-[0_8px_32px_0_rgba(99,102,241,0.06)]"
    >
      <div class="mb-4 flex items-center justify-between">
        <p class="text-[9px] font-semibold tracking-[0.12em] text-[#9CA3AF]">SPACE CHECK</p>
        <span class="rounded-full bg-[#F6F7FC] px-2 py-1 text-[8px] font-bold text-[#9CA3AF]"
          >KONSEPTUAL</span
        >
      </div>
      <div class="space-y-3">
        <div class="flex items-center gap-2.5">
          <span
            class="grid size-8 shrink-0 place-items-center rounded-lg bg-[#DCFCE7] text-[#16A34A]"
            ><Wind :size="15" :stroke-width="1.75"
          /></span>
          <div class="min-w-0 flex-1">
            <strong class="block text-[11px] text-[#374151]">{{
              ventilationOk ? 'Sirkulasi udara baik' : 'Perlu ruang terbuka'
            }}</strong><small class="block text-[9px] text-[#9CA3AF]">{{
              ventilationOk ? 'Aliran udara mendukung ruang' : 'Tambahkan area terbuka'
            }}</small>
          </div>
          <span class="grid size-5 place-items-center rounded-full bg-[#DCFCE7] text-[#16A34A]"
            ><Check :size="11" :stroke-width="2"
          /></span>
        </div>
        <div class="flex items-center gap-2.5">
          <span
            class="grid size-8 shrink-0 place-items-center rounded-lg bg-[#DCFCE7] text-[#16A34A]"
            ><Sun :size="15" :stroke-width="1.75"
          /></span>
          <div class="min-w-0 flex-1">
            <strong class="block text-[11px] text-[#374151]">Pencahayaan alami</strong
            ><small class="block text-[9px] text-[#9CA3AF]">{{
              hasGarden ? 'Taman terbuka tersedia' : 'Pertimbangkan bukaan'
            }}</small>
          </div>
          <span class="grid size-5 place-items-center rounded-full bg-[#DCFCE7] text-[#16A34A]"
            ><Check :size="11" :stroke-width="2"
          /></span>
        </div>
      </div>
      <div class="mt-3 space-y-2.5 border-t border-[#EEF0F5] pt-3">
        <div>
          <div class="mb-1.5 flex justify-between text-[9px] font-semibold text-[#9CA3AF]">
            <span>KDB · AREA TERTUTUP</span><strong class="text-[#374151]">{{ kdb }}%</strong>
          </div>
          <div class="h-1.5 overflow-hidden rounded-full bg-[#E4E6F0]">
            <div class="h-full rounded-full bg-[#6D67E4]" :style="{ width: `${kdb}%` }"></div>
          </div>
        </div>
        <div>
          <div class="mb-1.5 flex justify-between text-[9px] font-semibold text-[#9CA3AF]">
            <span>RTH · TAMAN</span><strong class="text-[#374151]">{{ greenAreaPercent }}%</strong>
          </div>
          <div class="h-1.5 overflow-hidden rounded-full bg-[#E4E6F0]">
            <div
              class="h-full rounded-full bg-[#6D67E4]"
              :style="{ width: `${greenAreaPercent}%` }"
            ></div>
          </div>
        </div>
      </div>
    </section>
  </aside>
</template>

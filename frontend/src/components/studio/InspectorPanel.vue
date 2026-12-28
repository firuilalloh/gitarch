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
      class="flex-1 rounded-2xl border border-studio-surface/60 bg-studio-surface/75 p-4 backdrop-blur-xl shadow-md shadow-studio-accent/5"
    >
      <div class="mb-4 flex items-center justify-between">
        <p class="text-[9px] font-semibold tracking-[0.12em] text-studio-muted/70">SPACE CHECK</p>
        <span
          class="rounded-full bg-studio-tint px-2 py-1 text-[8px] font-bold text-studio-muted/70"
          >KONSEPTUAL</span
        >
      </div>
      <template v-if="rooms.length">
        <div class="space-y-3">
          <div class="flex items-center gap-2.5">
            <span
              class="grid size-8 shrink-0 place-items-center rounded-lg bg-emerald-50 text-emerald-600"
              ><Wind :size="15" :stroke-width="1.75"
            /></span>
            <div class="min-w-0 flex-1">
              <strong class="block text-[11px] text-studio-ink/85">{{
                ventilationOk ? 'Sirkulasi udara baik' : 'Perlu ruang terbuka'
              }}</strong><small class="block text-[9px] text-studio-muted/70">{{
                ventilationOk ? 'Aliran udara mendukung ruang' : 'Tambahkan area terbuka'
              }}</small>
            </div>
            <span class="grid size-5 place-items-center rounded-full bg-emerald-50 text-emerald-600"
              ><Check :size="11" :stroke-width="2"
            /></span>
          </div>
          <div class="flex items-center gap-2.5">
            <span
              class="grid size-8 shrink-0 place-items-center rounded-lg bg-emerald-50 text-emerald-600"
              ><Sun :size="15" :stroke-width="1.75"
            /></span>
            <div class="min-w-0 flex-1">
              <strong class="block text-[11px] text-studio-ink/85">Pencahayaan alami</strong
              ><small class="block text-[9px] text-studio-muted/70">{{
                hasGarden ? 'Taman terbuka tersedia' : 'Pertimbangkan bukaan'
              }}</small>
            </div>
            <span class="grid size-5 place-items-center rounded-full bg-emerald-50 text-emerald-600"
              ><Check :size="11" :stroke-width="2"
            /></span>
          </div>
        </div>
        <div class="mt-3 space-y-2.5 border-t border-studio-line pt-3">
          <div>
            <div class="mb-1.5 flex justify-between text-[9px] font-semibold text-studio-muted/70">
              <span>KDB · AREA TERTUTUP</span><strong class="text-studio-ink/85">{{ kdb }}%</strong>
            </div>
            <div class="h-1.5 overflow-hidden rounded-full bg-studio-line">
              <div class="h-full rounded-full bg-studio-accent" :style="{ width: `${kdb}%` }"></div>
            </div>
          </div>
          <div>
            <div class="mb-1.5 flex justify-between text-[9px] font-semibold text-studio-muted/70">
              <span>RTH · TAMAN</span
              ><strong class="text-studio-ink/85">{{ greenAreaPercent }}%</strong>
            </div>
            <div class="h-1.5 overflow-hidden rounded-full bg-studio-line">
              <div
                class="h-full rounded-full bg-studio-accent"
                :style="{ width: `${greenAreaPercent}%` }"
              ></div>
            </div>
          </div>
        </div>
      </template>
      <div
        v-else
        class="flex flex-1 flex-col items-center justify-center rounded-xl border border-dashed border-studio-line bg-studio-tint/50 px-4 py-6 text-center"
      >
        <p class="text-[11px] font-semibold text-studio-ink/70">Belum ada ruang</p>
        <p class="mt-1 text-[10px] leading-4 text-studio-muted/70">
          Indikator sirkulasi, cahaya, KDB, dan RTH akan muncul setelah denah dibuat.
        </p>
      </div>
    </section>
  </aside>
</template>

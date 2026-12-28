<script setup>
import {
  ArrowDownToLine,
  ArrowRight,
  ArrowUpRight,
  Compass,
  Home,
  Layers3,
  Map,
} from 'lucide-vue-next'

defineProps({
  projectTitle: { type: String, default: '' },
  customPlan: Boolean,
  totalArea: { type: Number, default: 0 },
  lotWidth: { type: Number, default: null },
  lotLength: { type: Number, default: null },
  builtArea: Number,
  gardenArea: Number,
  kdb: Number,
  greenAreaPercent: Number,
  roomCount: Number,
  totalRooms: Number,
})
const emit = defineEmits(['export'])
</script>

<template>
  <div class="shrink-0">
    <header class="mb-3 flex items-end justify-between">
      <div>
        <div class="flex items-center gap-2.5">
          <h2 class="text-[22px] font-bold tracking-tight text-studio-ink">
            {{ projectTitle || (customPlan ? 'AI Generated Residence' : 'Small Family Residence') }}
          </h2>
        </div>
      </div>
      <div class="flex gap-2">
        <button
          class="flex h-9 items-center gap-2 rounded-xl border border-studio-line bg-studio-surface px-3 text-[11px] font-semibold text-studio-ink/80"
          @click="emit('export')"
        >
          <ArrowDownToLine :size="14" :stroke-width="1.75" />Export JSON
        </button>
        <button
          class="flex h-9 items-center gap-2 rounded-xl bg-studio-accent px-3.5 text-[11px] font-semibold text-studio-surface shadow-md shadow-studio-accent/20 hover:bg-studio-accent-hover"
          @click="emit('export')"
        >
          Bagikan <ArrowUpRight :size="13" :stroke-width="1.75" />
        </button>
      </div>
    </header>

    <section class="grid grid-cols-2 gap-3 xl:grid-cols-2">
      <article
        class="flex min-h-18 items-center gap-3 rounded-2xl border border-studio-surface/60 bg-studio-surface/75 p-3.5 backdrop-blur-xl shadow-md shadow-studio-accent/5"
      >
        <span
          class="grid size-9 shrink-0 place-items-center rounded-xl bg-studio-accent/10 text-studio-accent"
          ><Map :size="16" :stroke-width="1.75"
        /></span>
        <div class="min-w-0 flex flex-col items-start">
          <p class="text-[9px] font-semibold uppercase tracking-wider text-studio-muted/70">
            Luas lahan
          </p>
          <strong class="mt-0.5 block text-[20px] font-bold tabular-nums text-studio-ink">
            <template v-if="totalArea > 0"
              >{{ totalArea.toFixed(0) }}
              <small class="text-[11px] font-medium">m²</small></template
            >
            <template v-else>—</template>
          </strong>
          <small class="mt-0.5 text-[9px] text-studio-muted/70">{{
            lotWidth && lotLength ? `${lotWidth} × ${lotLength} m` : 'Belum diatur'
          }}</small>
        </div>
      </article>
      <article
        class="flex min-h-18 items-center gap-3 rounded-2xl border border-studio-surface/60 bg-studio-surface/75 p-3.5 backdrop-blur-xl shadow-md shadow-studio-accent/5"
      >
        <span
          class="grid size-9 shrink-0 place-items-center rounded-xl bg-studio-accent/10 text-studio-accent"
          ><Layers3 :size="16" :stroke-width="1.75"
        /></span>
        <div class="min-w-0 flex flex-col items-start">
          <p class="text-[9px] font-semibold uppercase tracking-wider text-studio-muted/70">
            Ruang terencana
          </p>
          <strong class="mt-0.5 block text-[20px] font-bold tabular-nums text-studio-ink"
            >{{ roomCount }} <small class="text-[11px] font-medium">ruang</small></strong
          >
          <small class="mt-0.5 text-[9px] text-studio-muted/70">{{ totalRooms }} area total</small>
        </div>
      </article>
    </section>
  </div>
</template>

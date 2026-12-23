<script setup>
defineProps({ selected: { type: Object, default: null }, rooms: { type: Array, required: true } })
defineEmits(['select-room'])

function categoryLabel(type) {
  return (
    {
      bedroom: 'Area privat',
      bath: 'Area servis',
      garden: 'Ruang terbuka hijau',
      outdoor: 'Area transisi',
      living: 'Area komunall',
      service: 'Area servis',
    }[type] || 'Area komunall'
  )
}
</script>

<template>
  <section
    class="flex min-h-0 flex-1 flex-col rounded-2xl border border-studio-surface/60 bg-studio-surface/75 p-4 backdrop-blur-xl shadow-md shadow-studio-accent/5"
  >
    <div class="mb-3 flex items-start justify-between">
      <div>
        <p class="mb-1 text-[9px] font-semibold tracking-[0.12em] text-studio-muted/70">
          ROOM INSPECTOR
        </p>
        <h3 class="text-[16px] font-bold text-studio-ink">Detail ruang</h3>
      </div>
      <span
        class="rounded-full bg-studio-tint px-2 py-1 text-[9px] font-semibold text-studio-muted/70"
        >{{ selected ? selected.id.toUpperCase() : '—' }}/{{
          String(rooms.length).padStart(2, '0')
        }}</span
      >
    </div>

    <div v-if="selected" class="rounded-xl border border-studio-accent/15 bg-studio-accent/5 p-3">
      <div class="mb-3 flex items-start justify-between gap-2">
        <strong class="text-[13px] font-bold text-studio-accent">{{ selected.nama }}</strong><span
          class="rounded-full bg-studio-surface px-2 py-1 text-[8px] font-semibold text-studio-muted"
          >{{ categoryLabel(selected.tipe) }}</span
        >
      </div>
      <div class="grid grid-cols-2 gap-2">
        <div>
          <p class="text-[8px] font-semibold uppercase tracking-wider text-studio-muted/70">
            Dimensi
          </p>
          <strong class="mt-1 block text-[12px] tabular-nums text-studio-ink/85"
            >{{ selected.w.toFixed(1) }} × {{ selected.l.toFixed(1) }} m</strong
          >
        </div>
        <div class="border-l border-studio-accent/15 pl-3">
          <p class="text-[8px] font-semibold uppercase tracking-wider text-studio-muted/70">Luas</p>
          <strong class="mt-1 block text-[12px] tabular-nums text-studio-ink/85"
            >{{ (selected.w * selected.l).toFixed(1) }} m²</strong
          >
        </div>
      </div>
    </div>

    <div class="mt-3 grid grid-cols-2 gap-2 overflow-hidden">
      <button
        v-for="room in rooms"
        :key="room.id"
        class="h-8 truncate rounded-lg border px-2 py-1.5 text-[11px] font-medium transition"
        :class="
          room.id === selected?.id
            ? 'border-studio-accent bg-studio-accent/10 text-studio-accent backdrop-blur-md'
            : 'border-studio-surface/70 bg-studio-surface/65 text-studio-muted backdrop-blur-md hover:border-studio-line hover:bg-studio-surface/85'
        "
        @click="$emit('select-room', room.id)"
      >
        {{ room.nama }}
      </button>
    </div>
  </section>
</template>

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
    class="flex min-h-0 flex-1 flex-col rounded-2xl border border-white/60 bg-white/75 p-4 backdrop-blur-xl shadow-[0_8px_32px_0_rgba(99,102,241,0.06)]"
  >
    <div class="mb-3 flex items-start justify-between">
      <div>
        <p class="mb-1 text-[9px] font-semibold tracking-[0.12em] text-[#9CA3AF]">ROOM INSPECTOR</p>
        <h3 class="text-[16px] font-bold text-[#1E1B4B]">Detail ruang</h3>
      </div>
      <span class="rounded-full bg-[#F6F7FC] px-2 py-1 text-[9px] font-semibold text-[#9CA3AF]"
        >{{ selected ? selected.id.toUpperCase() : '—' }}/{{
          String(rooms.length).padStart(2, '0')
        }}</span
      >
    </div>

    <div v-if="selected" class="rounded-xl border border-[#EDEBFB] bg-[#F3F2FF] p-3">
      <div class="mb-3 flex items-start justify-between gap-2">
        <strong class="text-[13px] font-bold text-[#4F46E5]">{{ selected.nama }}</strong><span
          class="rounded-full bg-white px-2 py-1 text-[8px] font-semibold text-[#6B7280]"
          >{{ categoryLabel(selected.tipe) }}</span
        >
      </div>
      <div class="grid grid-cols-2 gap-2">
        <div>
          <p class="text-[8px] font-semibold uppercase tracking-wider text-[#9CA3AF]">Dimensi</p>
          <strong class="mt-1 block text-[12px] tabular-nums text-[#374151]"
            >{{ selected.w.toFixed(1) }} × {{ selected.l.toFixed(1) }} m</strong
          >
        </div>
        <div class="border-l border-[#DDDDFC] pl-3">
          <p class="text-[8px] font-semibold uppercase tracking-wider text-[#9CA3AF]">Luas</p>
          <strong class="mt-1 block text-[12px] tabular-nums text-[#374151]"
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
            ? 'border-[#6D67E4] bg-[#EDEBFB]/85 text-[#4F46E5] backdrop-blur-md'
            : 'border-white/70 bg-white/65 text-[#6B7280] backdrop-blur-md hover:border-[#D8DAEA] hover:bg-white/85'
        "
        @click="$emit('select-room', room.id)"
      >
        {{ room.nama }}
      </button>
    </div>
  </section>
</template>

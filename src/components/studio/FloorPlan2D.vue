<script setup>
import { computed } from 'vue'

const props = defineProps({ layout: { type: Object, required: true }, selectedId: String })
const emit = defineEmits(['select'])
const colors = {
  bedroom: '#8ecbb2',
  bath: '#91c7d2',
  living: '#c4d28c',
  service: '#e3bd83',
  outdoor: '#c9d1a5',
  garden: '#9bc58f',
}
const width = computed(() => Number(props.layout?.kavling?.lebar) || 6)
const length = computed(() => Number(props.layout?.kavling?.panjang) || 10)
const vb = computed(() => `-1.6 -1.65 ${width.value + 3.2} ${length.value + 3.1}`)
const rooms = computed(() => props.layout?.ruangan || [])
const format = (n) => Number(n).toFixed(1).replace(/\.0$/, '')
</script>

<template>
  <svg
    class="plan-svg"
    :viewBox="vb"
    preserveAspectRatio="xMidYMid meet"
    role="img"
    aria-label="Denah rumah 2D interaktif"
  >
    <defs>
      <pattern id="plan-grid" width="0.5" height="0.5" patternUnits="userSpaceOnUse">
        <path d="M .5 0 L 0 0 0 .5" fill="none" stroke="#d7dfd7" stroke-width="0.012" />
        <circle cx="0" cy="0" r="0.018" fill="#bdc9be" />
      </pattern>
      <pattern
        id="garden-hatch"
        width="0.22"
        height="0.22"
        patternUnits="userSpaceOnUse"
        patternTransform="rotate(35)"
      >
        <line
          x1="0"
          y1="0"
          x2="0"
          y2="0.22"
          stroke="#9ab98d"
          stroke-opacity=".2"
          stroke-width=".04"
        />
      </pattern>
      <marker
        id="dim-arrow"
        markerWidth="0.16"
        markerHeight="0.16"
        refX="0.08"
        refY="0.08"
        orient="auto-start-reverse"
        markerUnits="userSpaceOnUse"
      >
        <path d="M .15 .01 L .01 .08 L .15 .15" fill="none" stroke="#66786d" stroke-width=".018" />
      </marker>
    </defs>
    <rect x="-1.6" y="-1.65" :width="width + 3.2" :height="length + 3.1" fill="url(#plan-grid)" />
    <text
      x="0"
      y="-1.05"
      fill="#61746a"
      font-size=".22"
      font-family="DM Mono, monospace"
      letter-spacing=".04"
    >
      N ↑ · DENAH KONSEPTUAL
    </text>
    <rect
      x="0"
      y="0"
      :width="width"
      :height="length"
      fill="#f4f6ef"
      stroke="#617369"
      stroke-width=".075"
    />
    <g
      v-for="room in rooms"
      :key="room.id"
      class="room-shape"
      :class="{ selected: selectedId === room.id }"
      @click="emit('select', room.id)"
    >
      <rect
        :x="room.x"
        :y="room.z"
        :width="room.w"
        :height="room.l"
        :fill="colors[room.tipe] || '#547365'"
        :fill-opacity="room.tipe === 'garden' || room.tipe === 'outdoor' ? 0.48 : 0.78"
        stroke="#f8faf5"
        stroke-width=".075"
      />
      <rect
        v-if="room.tipe === 'garden'"
        :x="room.x"
        :y="room.z"
        :width="room.w"
        :height="room.l"
        fill="url(#garden-hatch)"
        pointer-events="none"
      />
      <text
        :x="room.x + room.w / 2"
        :y="room.z + room.l / 2 - 0.09"
        text-anchor="middle"
        dominant-baseline="middle"
        class="room-name"
        :font-size="Math.min(0.24, room.w / 7)"
      >
        {{ room.nama }}
      </text>
      <text
        :x="room.x + room.w / 2"
        :y="room.z + room.l / 2 + 0.22"
        text-anchor="middle"
        dominant-baseline="middle"
        class="room-area"
        font-size=".18"
      >
        {{ format(room.w * room.l) }} m²
      </text>
      <title>
        {{ room.nama }} · {{ format(room.w) }} × {{ format(room.l) }} m ·
        {{ format(room.w * room.l) }} m²
      </title>
    </g>
    <g class="dimension">
      <line
        x1="0"
        y1="-0.42"
        :x2="width"
        y2="-0.42"
        marker-start="url(#dim-arrow)"
        marker-end="url(#dim-arrow)"
      />
      <line x1="0" y1="-0.18" x2="0" y2="-0.56" />
      <line :x1="width" y1="-0.18" :x2="width" y2="-0.56" />
      <rect :x="width / 2 - 0.42" y="-0.57" width=".84" height=".3" rx=".05" fill="#edf2eb" />
      <text :x="width / 2" y="-0.37" text-anchor="middle">{{ format(width) }} m</text>
      <line
        :x1="width + 0.42"
        y1="0"
        :x2="width + 0.42"
        :y2="length"
        marker-start="url(#dim-arrow)"
        marker-end="url(#dim-arrow)"
      />
      <line :x1="width + 0.16" y1="0" :x2="width + 0.57" y2="0" />
      <line :x1="width + 0.16" :y1="length" :x2="width + 0.57" :y2="length" />
      <text
        :x="width + 0.75"
        :y="length / 2"
        text-anchor="middle"
        :transform="`rotate(90 ${width + 0.75} ${length / 2})`"
      >
        {{ format(length) }} m
      </text>
    </g>
    <text x="0" :y="length + 0.62" fill="#61746a" font-size=".2" font-family="DM Mono, monospace">
      SKALA 1:100 · UKURAN DALAM METER
    </text>
  </svg>
</template>

<style scoped>
.plan-svg {
  width: 100%;
  height: 100%;
  overflow: visible;
}
.room-shape {
  cursor: pointer;
  transition: filter 0.16s ease;
}
.room-shape:hover rect:first-child {
  filter: brightness(1.05);
}
.room-shape.selected rect:first-child {
  stroke: #2f8062;
  stroke-width: 0.095;
  filter: saturate(1.12);
}
.room-name {
  fill: #20342a;
  font-family: 'Inter', sans-serif;
  font-weight: 700;
  pointer-events: none;
}
.room-area {
  fill: #40564a;
  font-family: 'DM Mono', monospace;
  pointer-events: none;
}
.dimension line {
  stroke: #73847a;
  stroke-width: 0.018;
  fill: none;
}
.dimension text {
  fill: #45594d;
  font-family: 'DM Mono', monospace;
  font-size: 0.2px;
}
</style>

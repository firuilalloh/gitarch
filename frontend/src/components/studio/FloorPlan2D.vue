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
        <path class="plan-grid-line" d="M .5 0 L 0 0 0 .5" fill="none" stroke-width="0.012" />
        <circle class="plan-grid-dot" cx="0" cy="0" r="0.018" />
      </pattern>
      <pattern
        id="garden-hatch"
        width="0.22"
        height="0.22"
        patternUnits="userSpaceOnUse"
        patternTransform="rotate(35)"
      >
        <line
          class="garden-hatch-line"
          x1="0"
          y1="0"
          x2="0"
          y2="0.22"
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
        <path class="dim-arrow" d="M .15 .01 L .01 .08 L .15 .15" fill="none" stroke-width=".018" />
      </marker>
    </defs>
    <rect x="-1.6" y="-1.65" :width="width + 3.2" :height="length + 3.1" fill="url(#plan-grid)" />
    <text class="plan-caption" x="0" y="-1.05" font-size=".22" letter-spacing=".04">
      N ↑ · DENAH KONSEPTUAL
    </text>
    <rect class="lot-outline" x="0" y="0" :width="width" :height="length" stroke-width=".075" />
    <g
      v-for="room in rooms"
      :key="room.id"
      class="room-shape"
      :class="{ selected: selectedId === room.id }"
      @click="emit('select', room.id)"
    >
      <rect
        class="room-cell"
        :x="room.x"
        :y="room.z"
        :width="room.w"
        :height="room.l"
        :fill="colors[room.tipe] || 'var(--color-studio-muted)'"
        :fill-opacity="room.tipe === 'garden' || room.tipe === 'outdoor' ? 0.48 : 0.78"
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
      <rect class="dimension-bg" :x="width / 2 - 0.42" y="-0.57" width=".84" height=".3" rx=".05" />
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
    <text class="plan-caption" x="0" :y="length + 0.62" font-size=".2">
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
.plan-grid-line {
  stroke: var(--color-studio-line);
}
.plan-grid-dot {
  fill: color-mix(in srgb, var(--color-studio-muted) 35%, transparent);
}
.garden-hatch-line {
  stroke: #10b981;
}
.dim-arrow {
  stroke: var(--color-studio-muted);
}
.plan-caption {
  fill: var(--color-studio-muted);
  font-family: var(--font-mono);
}
.lot-outline {
  fill: var(--color-studio-surface);
  stroke: var(--color-studio-ink);
}
.room-cell {
  stroke: var(--color-studio-surface);
}
.dimension-bg {
  fill: var(--color-studio-surface);
}
.room-shape {
  cursor: pointer;
  transition: filter 0.16s ease;
}
.room-shape:hover rect:first-child {
  filter: brightness(1.05);
}
.room-shape.selected rect:first-child {
  stroke: var(--color-studio-accent);
  stroke-width: 0.095;
  filter: saturate(1.12);
}
.room-name {
  fill: var(--color-studio-ink);
  font-family: var(--font-sans);
  font-weight: 700;
  pointer-events: none;
}
.room-area {
  fill: var(--color-studio-muted);
  font-family: var(--font-mono);
  pointer-events: none;
}
.dimension line {
  stroke: var(--color-studio-muted);
  stroke-width: 0.018;
  fill: none;
}
.dimension text {
  fill: var(--color-studio-muted);
  font-family: var(--font-mono);
  font-size: 0.2px;
}
</style>

<script setup>
import { ArrowLeft, Box, CircleHelp } from 'lucide-vue-next'
import { useRouter } from 'vue-router'

const props = defineProps({
  backTo: { type: [String, Object], default: null },
  backLabel: { type: String, default: 'Kembali' },
})

const router = useRouter()

function goBack() {
  if (props.backTo) {
    router.push(props.backTo)
  } else {
    router.back()
  }
}
</script>

<template>
  <header class="h-14 shrink-0 px-4 flex items-center justify-between bg-transparent">
    <div class="flex items-center gap-2.5">
      <button
        v-if="backTo"
        type="button"
        class="group flex h-8 shrink-0 items-center gap-1.5 rounded-full border border-studio-surface/70 bg-studio-surface/55 pl-2.5 pr-3 text-[11px] font-semibold text-studio-ink/75 backdrop-blur-md transition hover:border-studio-surface hover:bg-studio-surface/80 hover:text-studio-accent"
        :title="`Kembali ke ${backLabel}`"
        :aria-label="`Kembali ke ${backLabel}`"
        @click="goBack"
      >
        <ArrowLeft
          :size="15"
          :stroke-width="1.75"
          class="transition group-hover:-translate-x-0.5"
        />
        <span>{{ backLabel }}</span>
      </button>
      <span
        class="grid size-9 place-items-center rounded-lg bg-studio-accent text-studio-surface shadow-md shadow-studio-accent/20"
      >
        <Box :size="19" :stroke-width="1.75" />
      </span>
      <strong class="text-[16px] font-bold tracking-tight text-studio-ink">GitArch</strong>
      <span
        v-if="backTo"
        class="ml-1 hidden h-6 items-center rounded-full border border-studio-surface/70 bg-studio-surface/45 px-2.5 text-[10px] font-medium text-studio-muted backdrop-blur-md sm:flex"
      >
        Studio
      </span>
    </div>
    <button
      type="button"
      class="grid size-8 place-items-center rounded-full border border-studio-surface/70 bg-studio-surface/55 text-studio-muted backdrop-blur-md transition hover:border-studio-surface hover:bg-studio-surface/80 hover:text-studio-accent"
      title="Bantuan"
      aria-label="Bantuan"
    >
      <CircleHelp :size="17" :stroke-width="1.75" />
    </button>
  </header>
</template>

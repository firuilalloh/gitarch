<script setup>
import ToastMessage from './components/common/ToastMessage.vue'
import { useStudio } from './composables/useStudio.js'

const { toast } = useStudio()
</script>

<template>
  <div
    class="min-h-dvh w-full bg-[radial-gradient(circle_at_18%_12%,color-mix(in_srgb,var(--color-studio-accent)_10%,var(--color-studio-surface)),transparent_35%),radial-gradient(circle_at_78%_18%,var(--color-studio-tint),transparent_38%),linear-gradient(135deg,var(--color-studio-bg)_0%,var(--color-studio-tint)_48%,var(--color-studio-bg)_100%)] font-sans text-studio-ink"
  >
    <router-view />
    <ToastMessage :message="toast" @dismiss="toast = ''" />
  </div>
</template>

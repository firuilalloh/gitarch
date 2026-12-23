<script setup>
import ToastMessage from './components/common/ToastMessage.vue'
import { useStudio } from './composables/useStudio.js'

const { toast } = useStudio()
</script>

<template>
  <div
    class="min-h-dvh w-full bg-[radial-gradient(circle_at_18%_12%,rgba(238,240,252,0.95),transparent_35%),radial-gradient(circle_at_78%_18%,rgba(245,243,255,0.90),transparent_38%),linear-gradient(135deg,#EEF0FC_0%,#F5F3FF_48%,#E8ECFA_100%)] font-[Inter] text-[#1E1B4B]"
  >
    <router-view />
    <ToastMessage :message="toast" @dismiss="toast = ''" />
  </div>
</template>

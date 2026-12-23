<script setup>
import { X } from 'lucide-vue-next'

defineProps({ message: { type: String, default: '' } })
defineEmits(['dismiss'])
</script>

<template>
  <Transition name="toast">
    <div
      v-if="message"
      class="toast-message flex items-center gap-2"
      :class="{
        error: message.includes('tidak') || message.includes('belum') || message.includes('gagal'),
      }"
      role="status"
    >
      <span class="toast-indicator"></span>
      {{ message }}
      <button aria-label="Tutup notifikasi" @click="$emit('dismiss')"><X :size="14" /></button>
    </div>
  </Transition>
</template>

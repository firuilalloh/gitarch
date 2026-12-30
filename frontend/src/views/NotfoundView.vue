<script setup>
import { useRouter } from 'vue-router'
import { ArrowLeft, Compass, Home } from 'lucide-vue-next'

const router = useRouter()

function goBack() {
  if (window.history.length > 1) {
    router.back()
  } else {
    router.push('/projects')
  }
}

function goHome() {
  router.push('/projects')
}
</script>

<template>
  <div
    class="relative flex min-h-dvh w-full items-center justify-center overflow-hidden p-4"
    style="
      background-image:
        linear-gradient(to right, rgba(99, 102, 241, 0.06) 1px, transparent 1px),
        linear-gradient(to bottom, rgba(99, 102, 241, 0.06) 1px, transparent 1px);
      background-size: 32px 32px;
    "
  >
    <!-- Soft Accent Glow -->
    <div
      class="pointer-events-none absolute -top-24 -left-24 h-72 w-72 rounded-full bg-[#4F46E5]/15 blur-3xl"
    ></div>
    <div
      class="pointer-events-none absolute -right-24 -bottom-24 h-72 w-72 rounded-full bg-[#6366F1]/15 blur-3xl"
    ></div>

    <!-- Card -->
    <div
      class="relative z-10 w-full max-w-md rounded-3xl border border-white/90 bg-white/75 p-8 text-center shadow-[0_24px_80px_-20px_rgba(30,27,75,0.14)] backdrop-blur-xl sm:p-10"
    >
      <!-- Technical Label -->
      <div
        class="mb-6 inline-flex items-center gap-2 rounded-full border border-indigo-200/70 bg-indigo-50/80 px-3 py-1 text-[11px] font-medium text-[#4F46E5]"
      >
        <span>ERROR PAGE TIDAK DITEMUKAN</span>
      </div>

      <!-- Big Blueprint 404 -->
      <div class="relative my-2 flex items-center justify-center select-none">
        <span class="text-7xl font-extrabold tracking-tighter text-[#1E1B4B] sm:text-8xl">
          404
        </span>
      </div>

      <h1 class="text-lg font-bold tracking-tight text-[#1E1B4B]">
        Ruang yang kamu cari tidak ada
      </h1>
      <p class="mt-2 text-xs leading-relaxed text-[#6B7280]">
        Halaman atau tautan project ini mungkin sudah dihapus, dipindahkan, atau URL-nya salah
        ketik.
      </p>

      <!-- Actions -->
      <div class="mt-8 flex flex-col gap-2.5 sm:flex-row sm:justify-center">
        <button
          type="button"
          class="inline-flex items-center justify-center gap-2 rounded-xl border border-[#E5E7EB] bg-white px-4 py-2.5 text-xs font-semibold text-[#374151] transition hover:bg-[#F9FAFB]"
          @click="goBack"
        >
          <ArrowLeft class="h-3.5 w-3.5" />
          <span>Kembali</span>
        </button>
      </div>
    </div>
  </div>
</template>

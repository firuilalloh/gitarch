<script setup>
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuth } from '../composables/useAuth.js'

const router = useRouter()
const route = useRoute()
const { login } = useAuth()

const email = ref('')
const password = ref('')
const showPassword = ref(false)
const loading = ref(false)

function handleLogin() {
  loading.value = true

  // Simulasi request login sementara sebelum API backend siap
  setTimeout(() => {
    login('dummy-token', {
      name: email.value.split('@')[0] || 'User Demo',
      email: email.value,
    })
    loading.value = false
    const redirectPath = route.query.redirect || '/projects'
    router.push(redirectPath)
  }, 400)
}
</script>

<template>
  <div class="flex min-h-dvh w-full items-center justify-center p-4 lg:p-6">
    <div
      class="grid w-full max-w-5xl overflow-hidden rounded-3xl border border-white/80 bg-white/60 shadow-[0_24px_80px_-20px_rgba(30,27,75,0.18)] backdrop-blur-xl lg:min-h-[600px] lg:grid-cols-12"
    >
      <!-- Panel Kiri: Architectural Blueprint Visual -->
      <div
        class="relative hidden flex-col justify-between overflow-hidden bg-[#0B1020] p-10 text-white lg:col-span-6 lg:flex"
      >
        <!-- Grid Blueprint Background -->
        <div
          class="pointer-events-none absolute inset-0 opacity-25"
          style="
            background-image:
              linear-gradient(to right, #4f46e5 1px, transparent 1px),
              linear-gradient(to bottom, #4f46e5 1px, transparent 1px);
            background-size: 32px 32px;
          "
        ></div>

        <!-- Subtle Glow -->
        <div
          class="pointer-events-none absolute -top-24 -left-24 h-72 w-72 rounded-full bg-[#4F46E5]/30 blur-3xl"
        ></div>
        <div
          class="pointer-events-none absolute -right-24 -bottom-24 h-72 w-72 rounded-full bg-[#6366F1]/25 blur-3xl"
        ></div>

        <!-- Center Isometric/Plan Wireframe SVG -->
        <div class="relative z-10 my-24 flex items-center justify-center">
          <svg
            viewBox="0 0 360 240"
            class="w-full max-w-[360px] drop-shadow-[0_0_24px_rgba(99,102,241,0.35)]"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
          >
            <!-- Outer lot dashed -->
            <rect
              x="28"
              y="28"
              width="304"
              height="184"
              rx="2"
              stroke="#6366F1"
              stroke-opacity="0.4"
              stroke-dasharray="5 5"
            />
            <!-- Dimension lines -->
            <path d="M28 16 H332 M28 11 V21 M332 11 V21" stroke="#818CF8" stroke-opacity="0.5" stroke-width="1" />
            <text x="180" y="13" fill="#A5B4FC" font-size="9" font-family="monospace" text-anchor="middle">12.0 M</text>

            <!-- Main Floor Plan Geometry -->
            <rect x="52" y="48" width="256" height="144" stroke="#E0E7FF" stroke-width="1.5" fill="#4F46E5" fill-opacity="0.12" />
            <!-- Living Room -->
            <rect x="52" y="48" width="128" height="84" stroke="#A5B4FC" stroke-width="1.2" />
            <text x="116" y="94" fill="#C7D2FE" font-size="9" font-family="monospace" text-anchor="middle">R. KELUARGA</text>
            <!-- Kitchen -->
            <rect x="180" y="48" width="128" height="60" stroke="#A5B4FC" stroke-width="1.2" fill="#818CF8" fill-opacity="0.08" />
            <text x="244" y="82" fill="#C7D2FE" font-size="9" font-family="monospace" text-anchor="middle">DAPUR &amp; MAKAN</text>
            <!-- Bedroom 1 -->
            <rect x="52" y="132" width="100" height="60" stroke="#A5B4FC" stroke-width="1.2" />
            <text x="102" y="166" fill="#C7D2FE" font-size="9" font-family="monospace" text-anchor="middle">KAMAR 1</text>
            <!-- Bathroom -->
            <rect x="152" y="132" width="56" height="60" stroke="#818CF8" stroke-width="1" stroke-dasharray="3 2" />
            <text x="180" y="166" fill="#A5B4FC" font-size="8" font-family="monospace" text-anchor="middle">KM</text>
            <!-- Bedroom 2 -->
            <rect x="208" y="108" width="100" height="84" stroke="#A5B4FC" stroke-width="1.2" />
            <text x="258" y="154" fill="#C7D2FE" font-size="9" font-family="monospace" text-anchor="middle">KAMAR 2</text>

            <!-- Door Arc Hint -->
            <path d="M180 108 A20 20 0 0 0 160 128" stroke="#6366F1" stroke-width="1" stroke-dasharray="2 2" />

            <!-- Corner Nodes -->
            <circle cx="52" cy="48" r="3" fill="#818CF8" />
            <circle cx="308" cy="48" r="3" fill="#818CF8" />
            <circle cx="52" cy="192" r="3" fill="#818CF8" />
            <circle cx="308" cy="192" r="3" fill="#818CF8" />
          </svg>
        </div>

        <!-- Bottom Copy -->
        <div class="relative z-10">
          <h2 class="text-2xl font-bold tracking-tight text-white">GitArch AI</h2>
          <p class="mt-2 max-w-sm text-sm leading-relaxed text-indigo-100/70">
            Ubah ide dan kebutuhan ruang menjadi denah 2D dan pratinjau 3D secara presisi langsung dari browser.
          </p>
        </div>
      </div>

      <!-- Panel Kanan: Form Login Minimalist -->
      <div
        class="relative flex flex-col justify-center bg-white/80 p-8 sm:p-12 lg:col-span-6"
        style="
          background-image:
            linear-gradient(to right, rgba(99, 102, 241, 0.04) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(99, 102, 241, 0.04) 1px, transparent 1px);
          background-size: 24px 24px;
        "
      >
        <div class="mx-auto w-full max-w-sm">
          <!-- Brand Header -->
          <div class="mb-8 flex items-center gap-3">
            <div class="flex h-10 w-10 items-center justify-center rounded-xl bg-[#1E1B4B] text-white shadow-sm">
              <svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M12 2L3 7v10l9 5 9-5V7l-9-5z" />
                <path d="M12 22V12M3 7l9 5 9-5" />
              </svg>
            </div>
            <div>
              <h1 class="text-lg font-bold tracking-tight text-[#1E1B4B]">GitArch</h1>
              <p class="text-[11px] font-medium text-[#6B7280]">AI Architectural Workspace</p>
            </div>
          </div>

          <div class="mb-6">
            <h2 class="text-xl font-bold tracking-tight text-[#1E1B4B]">Masuk ke akun</h2>
            <p class="mt-1 text-xs text-[#6B7280]">Lanjutkan project denah dan eksplorasi desainmu.</p>
          </div>

          <!-- Form -->
          <form class="space-y-4" @submit.prevent="handleLogin">
            <div>
              <label class="mb-1.5 block text-xs font-medium text-[#374151]">Email</label>
              <input
                v-model="email"
                type="email"
                placeholder="nama@email.com"
                required
                class="w-full rounded-xl border border-[#E5E7EB] bg-white px-4 py-2.5 text-sm text-[#1E1B4B] outline-none transition placeholder:text-[#9CA3AF] focus:border-[#4F46E5] focus:ring-4 focus:ring-[#4F46E5]/10"
              />
            </div>

            <div>
              <div class="mb-1.5 flex items-center justify-between">
                <label class="text-xs font-medium text-[#374151]">Password</label>
                <button
                  type="button"
                  class="text-[11px] font-medium text-[#4F46E5] hover:underline"
                  @click="showPassword = !showPassword"
                >
                  {{ showPassword ? 'Sembunyikan' : 'Lihat' }}
                </button>
              </div>
              <input
                v-model="password"
                :type="showPassword ? 'text' : 'password'"
                placeholder="••••••••"
                required
                class="w-full rounded-xl border border-[#E5E7EB] bg-white px-4 py-2.5 text-sm text-[#1E1B4B] outline-none transition placeholder:text-[#9CA3AF] focus:border-[#4F46E5] focus:ring-4 focus:ring-[#4F46E5]/10"
              />
            </div>

            <button
              type="submit"
              :disabled="loading"
              class="mt-2 flex w-full items-center justify-center gap-2 rounded-xl bg-[#4F46E5] py-3 text-sm font-semibold text-white shadow-sm shadow-[#4F46E5]/25 transition hover:bg-[#4338CA] disabled:opacity-60"
            >
              <span>{{ loading ? 'Memproses...' : 'Masuk ke Workspace' }}</span>
              <span v-if="!loading">→</span>
            </button>
          </form>

          <p class="mt-6 text-center text-xs text-[#6B7280]">
            Belum punya akun?
            <span class="cursor-pointer font-semibold text-[#4F46E5] hover:underline">Daftar gratis</span>
          </p>
        </div>
      </div>
    </div>
  </div>
</template>
<script setup>
import { Eye, EyeOff } from 'lucide-vue-next'
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import * as THREE from 'three'
import { useAuth } from '../composables/useAuth.js'

const router = useRouter()
const route = useRoute()
const { login } = useAuth()

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

// State toggle Login <-> Register
const isRegister = ref(false)
const loading = ref(false)
const errorMsg = ref('')

// Form Login
const loginEmail = ref('')
const loginPassword = ref('')
const showLoginPassword = ref(false)

// Form Register
const regName = ref('')
const regEmail = ref('')
const regPassword = ref('')
const showRegPassword = ref(false)

// Three.js Refs
const threeContainer = ref(null)
let renderer, scene, camera, houseGroup, animationId

function switchMode(toRegister) {
  isRegister.value = toRegister
  errorMsg.value = ''
}

async function handleLogin() {
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await fetch(`${API_URL}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        email: loginEmail.value,
        password: loginPassword.value,
      }),
    })

    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Email atau password salah')

    login(data.access_token, data.user)
    router.push(route.query.redirect || '/projects')
  } catch (err) {
    errorMsg.value = err.message
  } finally {
    loading.value = false
  }
}

async function handleRegister() {
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await fetch(`${API_URL}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        full_name: regName.value,
        email: regEmail.value,
        password: regPassword.value,
      }),
    })

    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Gagal mendaftar')

    if (data.access_token) {
      login(data.access_token, data.user)
      router.push('/projects')
    } else {
      isRegister.value = false
      errorMsg.value = 'Registrasi berhasil! Silakan cek email untuk verifikasi.'
    }
  } catch (err) {
    errorMsg.value = err.message
  } finally {
    loading.value = false
  }
}

function handleGoogleLogin() {
  window.location.href = `${API_URL}/api/auth/google`
}

async function checkGoogleCallback() {
  const urlParams = new URLSearchParams(window.location.search)
  const code = urlParams.get('code')
  if (!code) return

  loading.value = true
  errorMsg.value = ''
  try {
    const res = await fetch(`${API_URL}/api/auth/google/callback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code }),
    })
    const data = await res.json()
    if (!res.ok) throw new Error(data.detail || 'Gagal memproses login Google')

    login(data.access_token, data.user)
    window.history.replaceState(null, '', window.location.pathname)
    router.push('/projects')
  } catch (err) {
    errorMsg.value = err.message
  } finally {
    loading.value = false
  }
}

function initThree() {
  const container = threeContainer.value
  if (!container) return

  const width = container.clientWidth
  const height = container.clientHeight

  scene = new THREE.Scene()

  camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 100)
  camera.position.set(5.5, 4.2, 6.2)
  camera.lookAt(0, 0.5, 0)

  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
  renderer.setSize(width, height)
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  container.appendChild(renderer.domElement)

  houseGroup = new THREE.Group()

  const studioStyle = getComputedStyle(document.documentElement)
  const readStudioColor = (name, fallback) =>
    studioStyle.getPropertyValue(`--color-studio-${name}`).trim() || fallback
  const studioAccent = new THREE.Color(readStudioColor('accent', '#6d67e4'))
  const studioAccentHover = new THREE.Color(readStudioColor('accent-hover', '#5b55d6'))
  const studioSurface = new THREE.Color(readStudioColor('surface', '#ffffff'))

  const grid = new THREE.GridHelper(10, 20, studioAccent, studioAccentHover)
  grid.position.y = 0
  houseGroup.add(grid)

  const glassMat = new THREE.MeshBasicMaterial({
    color: studioAccent,
    transparent: true,
    opacity: 0.14,
    side: THREE.DoubleSide,
  })
  const wireMat = new THREE.LineBasicMaterial({
    color: studioSurface.clone().lerp(studioAccent, 0.45),
    transparent: true,
    opacity: 0.85,
  })
  const accentWireMat = new THREE.LineBasicMaterial({
    color: studioAccent.clone().lerp(studioSurface, 0.3),
    transparent: true,
    opacity: 0.55,
  })

  function addBox(w, h, d, x, y, z, isAccent = false) {
    const geo = new THREE.BoxGeometry(w, h, d)
    const mesh = new THREE.Mesh(geo, glassMat)
    mesh.position.set(x, y + h / 2, z)
    houseGroup.add(mesh)

    const edges = new THREE.EdgesGeometry(geo)
    const line = new THREE.LineSegments(edges, isAccent ? accentWireMat : wireMat)
    line.position.copy(mesh.position)
    houseGroup.add(line)
  }

  addBox(4.4, 0.08, 3.6, 0, 0, 0, true)
  addBox(2.0, 1.35, 2.2, -0.9, 0.08, -0.4)
  addBox(1.8, 1.15, 1.6, 1.0, 0.08, -0.7)
  addBox(1.5, 1.0, 1.1, 0.8, 0.08, 0.85)
  addBox(1.8, 0.06, 0.9, -0.9, 0.08, 1.15, true)

  const roofGeo = new THREE.ConeGeometry(1.75, 0.95, 4)
  roofGeo.rotateY(Math.PI / 4)
  roofGeo.scale(1.1, 1, 1.18)
  const roofMesh = new THREE.Mesh(roofGeo, glassMat)
  roofMesh.position.set(-0.9, 1.43 + 0.475, -0.4)
  houseGroup.add(roofMesh)

  const roofEdges = new THREE.EdgesGeometry(roofGeo)
  const roofLine = new THREE.LineSegments(roofEdges, wireMat)
  roofLine.position.copy(roofMesh.position)
  houseGroup.add(roofLine)

  scene.add(houseGroup)

  let targetCamY = 4.2
  const onMouseMove = (e) => {
    const rect = container.getBoundingClientRect()
    const ny = (e.clientY - rect.top) / rect.height - 0.5
    targetCamY = 4.2 - ny * 1.4
  }
  container.addEventListener('mousemove', onMouseMove)

  const onResize = () => {
    if (!container || !renderer || !camera) return
    const w = container.clientWidth
    const h = container.clientHeight
    camera.aspect = w / h
    camera.updateProjectionMatrix()
    renderer.setSize(w, h)
  }
  window.addEventListener('resize', onResize)

  function animate() {
    animationId = requestAnimationFrame(animate)
    houseGroup.rotation.y += 0.002
    camera.position.y += (targetCamY - camera.position.y) * 0.05
    camera.lookAt(0, 0.5, 0)
    renderer.render(scene, camera)
  }
  animate()

  container._cleanup = () => {
    container.removeEventListener('mousemove', onMouseMove)
    window.removeEventListener('resize', onResize)
  }
}

onMounted(() => {
  initThree()
  checkGoogleCallback()
})

onBeforeUnmount(() => {
  if (animationId) cancelAnimationFrame(animationId)
  if (threeContainer.value?._cleanup) threeContainer.value._cleanup()
  if (renderer) renderer.dispose()
})
</script>

<template>
  <div class="flex min-h-dvh w-full items-center justify-center p-4 lg:p-6">
    <!-- Container Utama -->
    <div
      class="relative w-full max-w-5xl overflow-hidden rounded-3xl border border-studio-surface/80 bg-studio-surface/75 shadow-2xl shadow-studio-ink/15 backdrop-blur-xl lg:h-[640px]"
    >
      <!-- GRID DUA FORM (Kiri: Register, Kanan: Login) -->
      <div class="grid h-full w-full lg:grid-cols-2">
        <!-- FORM REGISTER (Sisi Kiri) -->
        <div
          class="flex flex-col justify-center p-8 sm:p-10 transition-all duration-700 ease-in-out"
          :class="[
            isRegister
              ? 'opacity-100 translate-x-0 pointer-events-auto'
              : 'hidden lg:flex lg:opacity-0 lg:-translate-x-8 lg:pointer-events-none',
          ]"
          style="
            background-image: linear-gradient(
                to right,
                color-mix(in srgb, var(--color-studio-accent) 4%, transparent) 1px,
                transparent 1px
              ),
              linear-gradient(
                to bottom,
                color-mix(in srgb, var(--color-studio-accent) 4%, transparent) 1px,
                transparent 1px
              );
            background-size: 24px 24px;
          "
        >
          <div class="mx-auto w-full max-w-sm">
            <div class="mb-5 flex items-center gap-2.5">
              <div
                class="flex h-9 w-9 items-center justify-center rounded-xl bg-studio-ink text-studio-surface shadow-sm"
              >
                <svg
                  class="h-4.5 w-4.5"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                >
                  <path d="M12 2L3 7v10l9 5 9-5V7l-9-5z" />
                  <path d="M12 22V12M3 7l9 5 9-5" />
                </svg>
              </div>
              <span class="text-base font-bold tracking-tight text-studio-ink">GitArch</span>
            </div>

            <h2 class="text-xl font-bold tracking-tight text-studio-ink">Buat akun baru</h2>
            <p class="mt-1 mb-5 text-xs text-studio-muted">
              Mulai rancang denah rumah 2D &amp; 3D dengan AI.
            </p>

            <!-- Error Banner -->
            <div
              v-if="errorMsg && isRegister"
              class="mb-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-600"
            >
              {{ errorMsg }}
            </div>

            <form class="space-y-3" @submit.prevent="handleRegister">
              <div>
                <label class="mb-1 block text-xs font-medium text-studio-ink/80"
                  >Nama Lengkap</label
                >
                <input
                  v-model="regName"
                  type="text"
                  placeholder="Nama kamu"
                  required
                  class="w-full rounded-xl border border-studio-line bg-studio-surface px-4 py-2.5 text-sm text-studio-ink outline-none transition placeholder:text-studio-muted/70 focus:border-studio-accent focus:ring-4 focus:ring-studio-accent/10"
                />
              </div>

              <div>
                <label class="mb-1 block text-xs font-medium text-studio-ink/80">Email</label>
                <input
                  v-model="regEmail"
                  type="email"
                  placeholder="nama@email.com"
                  required
                  class="w-full rounded-xl border border-studio-line bg-studio-surface px-4 py-2.5 text-sm text-studio-ink outline-none transition placeholder:text-studio-muted/70 focus:border-studio-accent focus:ring-4 focus:ring-studio-accent/10"
                />
              </div>

              <div>
                <label class="mb-1 block text-xs font-medium text-studio-ink/80">Password</label>
                <div class="relative">
                  <input
                    v-model="regPassword"
                    :type="showRegPassword ? 'text' : 'password'"
                    placeholder="Minimal 6 karakter"
                    required
                    class="w-full rounded-xl border border-studio-line bg-studio-surface py-2.5 pr-11 pl-4 text-sm text-studio-ink outline-none transition placeholder:text-studio-muted/70 focus:border-studio-accent focus:ring-4 focus:ring-studio-accent/10"
                  />
                  <button
                    type="button"
                    :aria-label="showRegPassword ? 'Sembunyikan password' : 'Lihat password'"
                    class="absolute top-1/2 right-3 -translate-y-1/2 text-studio-muted/70 transition hover:text-studio-accent"
                    @click="showRegPassword = !showRegPassword"
                  >
                    <EyeOff v-if="showRegPassword" class="h-4.5 w-4.5" />
                    <Eye v-else class="h-4.5 w-4.5" />
                  </button>
                </div>
              </div>

              <button
                type="submit"
                :disabled="loading"
                class="mt-1 flex w-full items-center justify-center gap-2 rounded-xl bg-studio-accent py-2.5 text-sm font-semibold text-studio-surface shadow-sm shadow-studio-accent/25 transition hover:bg-studio-accent-hover disabled:opacity-60 cursor-pointer"
              >
                <span>{{ loading ? 'Mendaftarkan...' : 'Daftar & Masuk' }}</span>
              </button>
            </form>

            <!-- Divider -->
            <div class="my-4 flex items-center gap-3">
              <div class="h-px flex-1 bg-studio-line"></div>
              <span class="text-[11px] text-studio-muted">atau</span>
              <div class="h-px flex-1 bg-studio-line"></div>
            </div>

            <!-- Google OAuth Button -->
            <button
              type="button"
              :disabled="loading"
              class="flex w-full items-center justify-center gap-2.5 rounded-xl border border-studio-line bg-studio-surface py-2.5 text-xs font-semibold text-studio-ink transition hover:bg-studio-ink/5 disabled:opacity-60 cursor-pointer"
              @click="handleGoogleLogin"
            >
              <svg class="h-4 w-4" viewBox="0 0 24 24">
                <path
                  fill="#4285F4"
                  d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                />
                <path
                  fill="#34A853"
                  d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                />
                <path
                  fill="#FBBC05"
                  d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
                />
                <path
                  fill="#EA4335"
                  d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
                />
              </svg>
              <span>Daftar dengan Google</span>
            </button>

            <p class="mt-4 text-center text-xs text-studio-muted">
              Sudah punya akun?
              <button
                type="button"
                class="font-semibold text-studio-accent hover:underline cursor-pointer"
                @click="switchMode(false)"
              >
                Masuk di sini
              </button>
            </p>
          </div>
        </div>

        <!-- FORM LOGIN (Sisi Kanan) -->
        <div
          class="flex flex-col justify-center p-8 sm:p-10 transition-all duration-700 ease-in-out"
          :class="[
            !isRegister
              ? 'opacity-100 translate-x-0 pointer-events-auto'
              : 'hidden lg:flex lg:opacity-0 lg:translate-x-8 lg:pointer-events-none',
          ]"
          style="
            background-image: linear-gradient(
                to right,
                color-mix(in srgb, var(--color-studio-accent) 4%, transparent) 1px,
                transparent 1px
              ),
              linear-gradient(
                to bottom,
                color-mix(in srgb, var(--color-studio-accent) 4%, transparent) 1px,
                transparent 1px
              );
            background-size: 24px 24px;
          "
        >
          <div class="mx-auto w-full max-w-sm">
            <div class="mb-5 flex items-center gap-2.5">
              <div
                class="flex h-9 w-9 items-center justify-center rounded-xl bg-studio-ink text-studio-surface shadow-sm"
              >
                <svg
                  class="h-4.5 w-4.5"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                >
                  <path d="M12 2L3 7v10l9 5 9-5V7l-9-5z" />
                  <path d="M12 22V12M3 7l9 5 9-5" />
                </svg>
              </div>
              <span class="text-base font-bold tracking-tight text-studio-ink">GitArch</span>
            </div>

            <h2 class="text-xl font-bold tracking-tight text-studio-ink">Masuk ke akun</h2>
            <p class="mt-1 mb-5 text-xs text-studio-muted">
              Lanjutkan project denah dan eksplorasi desainmu.
            </p>

            <!-- Error Banner -->
            <div
              v-if="errorMsg && !isRegister"
              class="mb-4 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-600"
            >
              {{ errorMsg }}
            </div>

            <form class="space-y-3.5" @submit.prevent="handleLogin">
              <div>
                <label class="mb-1 block text-xs font-medium text-studio-ink/80">Email</label>
                <input
                  v-model="loginEmail"
                  type="email"
                  placeholder="nama@email.com"
                  required
                  class="w-full rounded-xl border border-studio-line bg-studio-surface px-4 py-2.5 text-sm text-studio-ink outline-none transition placeholder:text-studio-muted/70 focus:border-studio-accent focus:ring-4 focus:ring-studio-accent/10"
                />
              </div>

              <div>
                <label class="mb-1 block text-xs font-medium text-studio-ink/80">Password</label>
                <div class="relative">
                  <input
                    v-model="loginPassword"
                    :type="showLoginPassword ? 'text' : 'password'"
                    placeholder="••••••••"
                    required
                    class="w-full rounded-xl border border-studio-line bg-studio-surface py-2.5 pr-11 pl-4 text-sm text-studio-ink outline-none transition placeholder:text-studio-muted/70 focus:border-studio-accent focus:ring-4 focus:ring-studio-accent/10"
                  />
                  <button
                    type="button"
                    :aria-label="showLoginPassword ? 'Sembunyikan password' : 'Lihat password'"
                    class="absolute top-1/2 right-3 -translate-y-1/2 text-studio-muted/70 transition hover:text-studio-accent"
                    @click="showLoginPassword = !showLoginPassword"
                  >
                    <EyeOff v-if="showLoginPassword" class="h-4.5 w-4.5" />
                    <Eye v-else class="h-4.5 w-4.5" />
                  </button>
                </div>
              </div>

              <button
                type="submit"
                :disabled="loading"
                class="mt-1 flex w-full items-center justify-center gap-2 rounded-xl bg-studio-accent py-2.5 text-sm font-semibold text-studio-surface shadow-sm shadow-studio-accent/25 transition hover:bg-studio-accent-hover disabled:opacity-60 cursor-pointer"
              >
                <span>{{ loading ? 'Memproses...' : 'Masuk' }}</span>
              </button>
            </form>

            <!-- Divider -->
            <div class="my-4 flex items-center gap-3">
              <div class="h-px flex-1 bg-studio-line"></div>
              <span class="text-[11px] text-studio-muted">atau</span>
              <div class="h-px flex-1 bg-studio-line"></div>
            </div>

            <!-- Google OAuth Button -->
            <button
              type="button"
              :disabled="loading"
              class="flex w-full items-center justify-center gap-2.5 rounded-xl border border-studio-line bg-studio-surface py-2.5 text-xs font-semibold text-studio-ink transition hover:bg-studio-ink/5 disabled:opacity-60 cursor-pointer"
              @click="handleGoogleLogin"
            >
              <svg class="h-4 w-4" viewBox="0 0 24 24">
                <path
                  fill="#4285F4"
                  d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                />
                <path
                  fill="#34A853"
                  d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                />
                <path
                  fill="#FBBC05"
                  d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
                />
                <path
                  fill="#EA4335"
                  d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
                />
              </svg>
              <span>Masuk dengan Google</span>
            </button>

            <p class="mt-5 text-center text-xs text-studio-muted">
              Belum punya akun?
              <button
                type="button"
                class="font-semibold text-studio-accent hover:underline cursor-pointer"
                @click="switchMode(true)"
              >
                Daftar gratis
              </button>
            </p>
          </div>
        </div>
      </div>

      <!-- SLIDING 3D THREE.JS PANEL (Hanya tampil di Desktop lg+) -->
      <div
        class="pointer-events-auto absolute top-0 left-0 z-20 hidden h-full w-1/2 flex-col justify-between overflow-hidden bg-studio-ink p-8 text-studio-surface transition-transform duration-700 ease-in-out lg:flex"
        :class="isRegister ? 'translate-x-full' : 'translate-x-0'"
      >
        <div
          class="pointer-events-none absolute -top-20 -left-20 h-64 w-64 rounded-full bg-studio-accent/30 blur-3xl"
        ></div>
        <div
          class="pointer-events-none absolute -right-20 -bottom-20 h-64 w-64 rounded-full bg-studio-accent-hover/25 blur-3xl"
        ></div>

        <div
          ref="threeContainer"
          class="relative z-10 my-10 h-85 w-full cursor-grab active:cursor-grabbing"
        ></div>

        <div class="relative z-10">
          <h2 class="text-2xl font-bold tracking-tight text-studio-surface">
            {{ isRegister ? 'Mulai dari Satu Prompt' : 'GitArch AI' }}
          </h2>
          <p class="mt-1.5 text-xs leading-relaxed text-studio-surface/70">
            {{
              isRegister
                ? 'Buat akun untuk menyimpan semua rancangan denah 2D dan model 3D secara otomatis.'
                : 'Ubah ide dan kebutuhan ruang menjadi denah 2D dan pratinjau 3D secara presisi langsung dari browser.'
            }}
          </p>
        </div>
      </div>
    </div>
  </div>
</template>
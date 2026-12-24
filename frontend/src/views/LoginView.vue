<script setup>
import { Eye, EyeOff } from 'lucide-vue-next'
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import * as THREE from 'three'
import { useAuth } from '../composables/useAuth.js'

const router = useRouter()
const route = useRoute()
const { login } = useAuth()

// State toggle Login <-> Register
const isRegister = ref(false)
const loading = ref(false)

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
let targetRotX = 0.25
let targetRotY = -0.6

function handleLogin() {
  loading.value = true
  setTimeout(() => {
    login('dummy-token', {
      name: loginEmail.value.split('@')[0] || 'User Demo',
      email: loginEmail.value,
    })
    loading.value = false
    router.push(route.query.redirect || '/projects')
  }, 400)
}

function handleRegister() {
  loading.value = true
  setTimeout(() => {
    login('dummy-token', {
      name: regName.value || regEmail.value.split('@')[0] || 'User Baru',
      email: regEmail.value,
    })
    loading.value = false
    router.push('/projects')
  }, 400)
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

  // Satu grup utama berisi Grid + Rumah supaya selalu sejajar & rata
  houseGroup = new THREE.Group()

  // Grid CAD dimasukkan ke dalam houseGroup, pas di y = 0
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

  // Pelat lantai / kavling (menempel pas di atas grid y = 0)
  addBox(4.4, 0.08, 3.6, 0, 0, 0, true)

  // Massa ruang utama (mulai dari atas pelat lantai y = 0.08)
  addBox(2.0, 1.35, 2.2, -0.9, 0.08, -0.4)
  addBox(1.8, 1.15, 1.6, 1.0, 0.08, -0.7)
  addBox(1.5, 1.0, 1.1, 0.8, 0.08, 0.85)
  // Teras depan
  addBox(1.8, 0.06, 0.9, -0.9, 0.08, 1.15, true)

  // Atap limas wireframe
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
    // Gerak mouse cuma ngatur tinggi kamera dikit biar grid & rumah tetap datar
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
    // Muter sumbu Y saja -> rumah & grid selalu rata 100%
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
      class="relative w-full max-w-5xl overflow-hidden rounded-3xl border border-studio-surface/80 bg-studio-surface/75 shadow-2xl shadow-studio-ink/15 backdrop-blur-xl lg:h-[600px]"
    >
      <!-- GRID DUA FORM (Kiri: Register, Kanan: Login) -->
      <div class="grid h-full w-full lg:grid-cols-2">
        <!-- FORM REGISTER (Sisi Kiri) -->
        <div
          class="flex flex-col justify-center p-8 sm:p-12 transition-all duration-700 ease-in-out"
          :class="[
            isRegister
              ? 'opacity-100 translate-x-0 pointer-events-auto'
              : 'hidden lg:flex lg:opacity-0 lg:-translate-x-8 lg:pointer-events-none',
          ]"
          style="
            background-image:
              linear-gradient(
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
            <div class="mb-6 flex items-center gap-2.5">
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
            <p class="mt-1 mb-6 text-xs text-studio-muted">
              Mulai rancang denah rumah 2D &amp; 3D dengan AI.
            </p>

            <form class="space-y-3.5" @submit.prevent="handleRegister">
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
                class="mt-2 flex w-full items-center justify-center gap-2 rounded-xl bg-studio-accent py-3 text-sm font-semibold text-studio-surface shadow-sm shadow-studio-accent/25 transition hover:bg-studio-accent-hover disabled:opacity-60"
              >
                <span>{{ loading ? 'Mendaftarkan...' : 'Daftar & Masuk' }}</span>
                <span v-if="!loading"></span>
              </button>
            </form>

            <p class="mt-5 text-center text-xs text-studio-muted">
              Sudah punya akun?
              <button
                type="button"
                class="font-semibold text-studio-accent hover:underline cursor-pointer"
                @click="isRegister = false"
              >
                Masuk di sini
              </button>
            </p>
          </div>
        </div>

        <!-- FORM LOGIN (Sisi Kanan) -->
        <div
          class="flex flex-col justify-center p-8 sm:p-12 transition-all duration-700 ease-in-out"
          :class="[
            !isRegister
              ? 'opacity-100 translate-x-0 pointer-events-auto'
              : 'hidden lg:flex lg:opacity-0 lg:translate-x-8 lg:pointer-events-none',
          ]"
          style="
            background-image:
              linear-gradient(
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
            <div class="mb-6 flex items-center gap-2.5">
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
            <p class="mt-1 mb-6 text-xs text-studio-muted">
              Lanjutkan project denah dan eksplorasi desainmu.
            </p>

            <form class="space-y-4" @submit.prevent="handleLogin">
              <div>
                <label class="mb-1.5 block text-xs font-medium text-studio-ink/80">Email</label>
                <input
                  v-model="loginEmail"
                  type="email"
                  placeholder="nama@email.com"
                  required
                  class="w-full rounded-xl border border-studio-line bg-studio-surface px-4 py-2.5 text-sm text-studio-ink outline-none transition placeholder:text-studio-muted/70 focus:border-studio-accent focus:ring-4 focus:ring-studio-accent/10"
                />
              </div>

              <div>
                <label class="mb-1.5 block text-xs font-medium text-studio-ink/80">Password</label>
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
                class="mt-2 flex w-full items-center justify-center gap-2 rounded-xl bg-studio-accent py-3 text-sm font-semibold text-studio-surface shadow-sm shadow-studio-accent/25 transition hover:bg-studio-accent-hover disabled:opacity-60"
              >
                <span>{{ loading ? 'Memproses...' : 'Masuk' }}</span>
                <span v-if="!loading"></span>
              </button>
            </form>

            <p class="mt-6 text-center text-xs text-studio-muted">
              Belum punya akun?
              <button
                type="button"
                class="font-semibold text-studio-accent hover:underline cursor-pointer"
                @click="isRegister = true"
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
        <!-- Subtle Glow -->
        <div
          class="pointer-events-none absolute -top-20 -left-20 h-64 w-64 rounded-full bg-studio-accent/30 blur-3xl"
        ></div>
        <div
          class="pointer-events-none absolute -right-20 -bottom-20 h-64 w-64 rounded-full bg-studio-accent-hover/25 blur-3xl"
        ></div>

        <!-- Top Technical Label -->

        <!-- Three.js Canvas Container -->
        <div
          ref="threeContainer"
          class="relative z-10 my-10 h-85 w-full cursor-grab active:cursor-grabbing"
        ></div>

        <!-- Bottom Dynamic Copy -->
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

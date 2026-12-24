<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { LayoutGrid, Grid3x3, List, LogOut, Plus, Search, Trash2 } from 'lucide-vue-next'
import { useAuth } from '../composables/useAuth.js'

const router = useRouter()
const { user, logout } = useAuth()

// Mode tampilan: 'large' | 'compact' | 'list'
const viewMode = ref('large')
const searchQuery = ref('')

// Data dummy dengan koordinat mini-denah biar preview-nya hidup sebelum konek BE
const projects = ref([
  {
    id: '1',
    title: 'Small Family Residence',
    tag: 'Tipe 36 • Minimalis',
    width: 6,
    length: 10,
    rooms: 6,
    kdb: 60,
    updatedAt: 'Baru saja',
    previewRooms: [
      { x: 10, y: 10, w: 80, h: 22, color: '#86EFAC' },
      { x: 10, y: 34, w: 46, h: 36, color: '#A5B4FC' },
      { x: 58, y: 34, w: 32, h: 17, color: '#FDE68A' },
      { x: 58, y: 53, w: 32, h: 17, color: '#FDBA74' },
      { x: 10, y: 72, w: 38, h: 38, color: '#93C5FD' },
      { x: 50, y: 72, w: 40, h: 38, color: '#6EE7B7' },
    ],
  },
  {
    id: '2',
    title: 'Minimalist Corner House',
    tag: 'Hook • 2 Lantai',
    width: 8,
    length: 12,
    rooms: 8,
    kdb: 55,
    updatedAt: '2 jam lalu',
    previewRooms: [
      { x: 10, y: 10, w: 50, h: 45, color: '#A5B4FC' },
      { x: 62, y: 10, w: 28, h: 45, color: '#86EFAC' },
      { x: 10, y: 57, w: 38, h: 25, color: '#FDE68A' },
      { x: 50, y: 57, w: 40, h: 25, color: '#93C5FD' },
      { x: 10, y: 84, w: 80, h: 26, color: '#6EE7B7' },
    ],
  },
  {
    id: '3',
    title: 'Compact Tropical Studio',
    tag: 'Tipe 45 • Taman Dalam',
    width: 7,
    length: 11,
    rooms: 5,
    kdb: 58,
    updatedAt: 'Kemarin',
    previewRooms: [
      { x: 10, y: 10, w: 80, h: 30, color: '#93C5FD' },
      { x: 10, y: 42, w: 52, h: 34, color: '#A5B4FC' },
      { x: 64, y: 42, w: 26, h: 34, color: '#86EFAC' },
      { x: 10, y: 78, w: 80, h: 32, color: '#FDE68A' },
    ],
  },
])

const filteredProjects = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return projects.value
  return projects.value.filter(
    (p) => p.title.toLowerCase().includes(q) || p.tag.toLowerCase().includes(q),
  )
})

function createProject() {
  const newId = String(Date.now())
  router.push(`/studio/${newId}`)
}

function openProject(id) {
  router.push(`/studio/${id}`)
}

function deleteProject(id, event) {
  event.stopPropagation()
  projects.value = projects.value.filter((p) => p.id !== id)
}

function handleLogout() {
  logout()
  router.push('/login')
}
</script>

<template>
  <div class="min-h-dvh w-full">
    <!-- Top Navbar Glass -->
    <nav
      class="sticky top-0 z-20 border-b border-studio-surface/70 bg-studio-surface/65 backdrop-blur-xl"
    >
      <div class="mx-auto flex h-14 max-w-7xl items-center justify-between px-4 sm:px-6">
        <div class="flex items-center gap-2.5">
          <div
            class="flex h-8 w-8 items-center justify-center rounded-lg bg-studio-ink text-studio-surface shadow-xs"
          >
            <svg
              class="h-4 w-4"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="2"
            >
              <path d="M12 2L3 7v10l9 5 9-5V7l-9-5z" />
              <path d="M12 22V12M3 7l9 5 9-5" />
            </svg>
          </div>
          <span class="text-sm font-bold tracking-tight text-studio-ink">GitArch</span>
        </div>

        <div class="flex items-center gap-3">
          <div
            class="hidden items-center gap-2 rounded-full border border-studio-surface/80 bg-studio-surface/70 px-3 py-1 text-xs text-studio-ink/75 sm:flex"
          >
            <span class="h-2 w-2 rounded-full bg-emerald-500"></span>
            <span class="font-medium text-studio-ink">{{ user?.name || 'Arsitek Studio' }}</span>
          </div>

          <button
            type="button"
            class="flex items-center gap-1.5 rounded-xl border border-studio-line bg-studio-surface/90 px-3 py-1.5 text-xs font-medium text-studio-ink/80 transition hover:border-red-200 hover:bg-red-50 hover:text-red-600"
            @click="handleLogout"
          >
            <LogOut class="h-3.5 w-3.5" />
            <span>Logout</span>
          </button>
        </div>
      </div>
    </nav>

    <!-- Main Container -->
    <main class="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <!-- Page Title & Primary Action -->
      <div class="mb-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <button
          type="button"
          class="inline-flex items-center justify-center gap-2 rounded-xl bg-studio-accent px-4 py-2.5 text-xs font-semibold text-studio-surface shadow-sm shadow-studio-accent/25 transition hover:bg-studio-accent-hover"
          @click="createProject"
        >
          <Plus class="h-4 w-4" :stroke-width="2.2" />
          <span>Project Baru</span>
        </button>
      </div>

      <!-- Toolbar: Search + View Mode Switcher -->
      <div
        class="mb-6 flex flex-col justify-between gap-3 rounded-2xl border border-studio-surface/80 bg-studio-surface/65 p-3 shadow-xs backdrop-blur-md sm:flex-row sm:items-center"
      >
        <!-- Search -->
        <div class="relative flex-1 sm:max-w-xs">
          <Search
            class="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-studio-muted/70"
          />
          <input
            v-model="searchQuery"
            type="text"
            placeholder="Cari nama project atau tipe..."
            class="w-full rounded-xl border border-studio-line/80 bg-studio-surface/90 py-1.5 pr-3 pl-8.5 text-xs text-studio-ink outline-none transition placeholder:text-studio-muted/70 focus:border-studio-accent"
          />
        </div>

        <!-- Right Controls: Count + Layout Switcher -->
        <div class="flex items-center justify-between gap-3 sm:justify-end">
          <span class="font-mono text-[11px] text-studio-muted">
            {{ filteredProjects.length }} PROJECT
          </span>

          <div class="inline-flex rounded-xl border border-studio-line/80 bg-studio-tint/80 p-1">
            <!-- Large Grid Button -->
            <button
              type="button"
              title="Tampilan Kotak Besar"
              class="flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[11px] font-medium transition"
              :class="
                viewMode === 'large'
                  ? 'bg-studio-surface text-studio-ink shadow-xs'
                  : 'text-studio-muted hover:text-studio-ink'
              "
              @click="viewMode = 'large'"
            >
              <LayoutGrid class="h-3.5 w-3.5" />
              <span class="hidden md:inline">Large</span>
            </button>

            <!-- Compact Grid Button -->
            <button
              type="button"
              title="Tampilan Kotak Kecil"
              class="flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[11px] font-medium transition"
              :class="
                viewMode === 'compact'
                  ? 'bg-studio-surface text-studio-ink shadow-xs'
                  : 'text-studio-muted hover:text-studio-ink'
              "
              @click="viewMode = 'compact'"
            >
              <Grid3x3 class="h-3.5 w-3.5" />
              <span class="hidden md:inline">Compact</span>
            </button>

            <!-- List View Button -->
            <button
              type="button"
              title="Tampilan List"
              class="flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[11px] font-medium transition"
              :class="
                viewMode === 'list'
                  ? 'bg-studio-surface text-studio-ink shadow-xs'
                  : 'text-studio-muted hover:text-studio-ink'
              "
              @click="viewMode = 'list'"
            >
              <List class="h-3.5 w-3.5" />
              <span class="hidden md:inline">List</span>
            </button>
          </div>
        </div>
      </div>

      <!-- MODE 1: LARGE GRID -->
      <div v-if="viewMode === 'large'" class="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
        <div
          v-for="project in filteredProjects"
          :key="project.id"
          class="group cursor-pointer overflow-hidden rounded-2xl border border-studio-surface/90 bg-studio-surface/75 shadow-xs backdrop-blur-md transition duration-200 hover:-translate-y-1 hover:border-studio-accent/30 hover:shadow-lg hover:shadow-studio-ink/5"
          @click="openProject(project.id)"
        >
          <!-- Blueprint Preview Canvas -->
          <div
            class="relative flex h-44 items-center justify-center overflow-hidden border-b border-studio-line bg-studio-tint p-4"
            style="
              background-image:
                linear-gradient(
                  to right,
                  color-mix(in srgb, var(--color-studio-accent) 8%, transparent) 1px,
                  transparent 1px
                ),
                linear-gradient(
                  to bottom,
                  color-mix(in srgb, var(--color-studio-accent) 8%, transparent) 1px,
                  transparent 1px
                );
              background-size: 16px 16px;
            "
          >
            <span
              class="absolute top-3 left-3 rounded-md border border-studio-surface/80 bg-studio-surface/85 px-2 py-0.5 font-mono text-[10px] font-medium text-studio-accent backdrop-blur-xs"
            >
              {{ project.width }}×{{ project.length }}M • {{ project.width * project.length }}M²
            </span>

            <button
              type="button"
              title="Hapus project"
              class="absolute top-3 right-3 rounded-lg border border-studio-line bg-studio-surface/90 p-1.5 text-studio-muted/70 opacity-0 transition group-hover:opacity-100 hover:border-red-200 hover:text-red-500"
              @click="deleteProject(project.id, $event)"
            >
              <Trash2 class="h-3.5 w-3.5" />
            </button>

            <!-- Mini SVG Floor Plan -->
            <svg
              viewBox="0 0 100 120"
              class="h-32 w-28 drop-shadow-xs transition duration-300 group-hover:scale-105"
            >
              <rect
                x="8"
                y="8"
                width="84"
                height="104"
                fill="var(--color-studio-surface)"
                stroke="var(--color-studio-ink)"
                stroke-width="1.5"
              />
              <rect
                v-for="(r, idx) in project.previewRooms"
                :key="idx"
                :x="r.x"
                :y="r.y"
                :width="r.w"
                :height="r.h"
                :fill="r.color"
                fill-opacity="0.45"
                stroke="var(--color-studio-ink)"
                stroke-width="0.8"
              />
            </svg>
          </div>

          <!-- Card Footer -->
          <div class="p-4">
            <div class="flex items-start justify-between gap-2">
              <div>
                <h2 class="text-sm font-bold text-studio-ink group-hover:text-studio-accent">
                  {{ project.title }}
                </h2>
                <p class="mt-0.5 text-[11px] text-studio-muted">{{ project.tag }}</p>
              </div>
              <span
                class="rounded-md bg-studio-accent/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-studio-accent"
              >
                KDB {{ project.kdb }}%
              </span>
            </div>

            <div
              class="mt-4 flex items-center justify-between border-t border-studio-line pt-3 text-[11px] text-studio-muted"
            >
              <span>{{ project.rooms }} Ruang Terencana</span>
              <span>{{ project.updatedAt }}</span>
            </div>
          </div>
        </div>

        <!-- Card Tambah Project Baru -->
        <button
          type="button"
          class="flex min-h-[260px] flex-col items-center justify-center rounded-2xl border-2 border-dashed border-studio-accent/30 bg-studio-surface/40 p-6 text-center transition hover:border-studio-accent hover:bg-studio-surface/70"
          @click="createProject"
        >
          <div
            class="flex h-11 w-11 items-center justify-center rounded-2xl bg-studio-accent/10 text-studio-accent"
          >
            <Plus class="h-5 w-5" />
          </div>
          <span class="mt-3 text-xs font-bold text-studio-ink">Buat Denah Baru</span>
          <span class="mt-1 max-w-[200px] text-[11px] text-studio-muted">
            Mulai dari prompt AI atau pilih ukuran kavling kosong
          </span>
        </button>
      </div>

      <!-- MODE 2: COMPACT GRID (Kotak Kecil) -->
      <div
        v-else-if="viewMode === 'compact'"
        class="grid grid-cols-2 gap-3.5 sm:grid-cols-3 lg:grid-cols-4"
      >
        <div
          v-for="project in filteredProjects"
          :key="project.id"
          class="group cursor-pointer rounded-2xl border border-studio-surface/90 bg-studio-surface/80 p-3.5 shadow-xs backdrop-blur-md transition hover:-translate-y-0.5 hover:border-studio-accent/30 hover:shadow-md"
          @click="openProject(project.id)"
        >
          <div
            class="mb-3 flex h-24 items-center justify-center rounded-xl border border-studio-line bg-studio-tint"
            style="
              background-image:
                linear-gradient(
                  to right,
                  color-mix(in srgb, var(--color-studio-accent) 8%, transparent) 1px,
                  transparent 1px
                ),
                linear-gradient(
                  to bottom,
                  color-mix(in srgb, var(--color-studio-accent) 8%, transparent) 1px,
                  transparent 1px
                );
              background-size: 12px 12px;
            "
          >
            <svg viewBox="0 0 100 120" class="h-18 w-16">
              <rect
                x="8"
                y="8"
                width="84"
                height="104"
                fill="var(--color-studio-surface)"
                stroke="var(--color-studio-ink)"
                stroke-width="1.5"
              />
              <rect
                v-for="(r, idx) in project.previewRooms"
                :key="idx"
                :x="r.x"
                :y="r.y"
                :width="r.w"
                :height="r.h"
                :fill="r.color"
                fill-opacity="0.5"
                stroke="var(--color-studio-ink)"
                stroke-width="0.8"
              />
            </svg>
          </div>

          <h2 class="truncate text-xs font-bold text-studio-ink group-hover:text-studio-accent">
            {{ project.title }}
          </h2>
          <div
            class="mt-1.5 flex items-center justify-between font-mono text-[10px] text-studio-muted"
          >
            <span>{{ project.width }}×{{ project.length }}m • {{ project.rooms }}R</span>
            <span>{{ project.updatedAt }}</span>
          </div>
        </div>

        <button
          type="button"
          class="flex min-h-[164px] flex-col items-center justify-center rounded-2xl border-2 border-dashed border-studio-accent/30 bg-studio-surface/40 p-4 text-center transition hover:border-studio-accent hover:bg-studio-surface/70"
          @click="createProject"
        >
          <Plus class="h-5 w-5 text-studio-accent" />
          <span class="mt-1 text-xs font-semibold text-studio-ink">Project Baru</span>
        </button>
      </div>

      <!-- MODE 3: LIST VIEW (Baris Kecil Rapi) -->
      <div
        v-else
        class="overflow-hidden rounded-2xl border border-studio-surface/90 bg-studio-surface/80 shadow-xs backdrop-blur-md"
      >
        <div class="divide-y divide-studio-line">
          <div
            v-for="project in filteredProjects"
            :key="project.id"
            class="group flex cursor-pointer items-center justify-between gap-4 px-4 py-3 transition hover:bg-studio-accent/10/40"
            @click="openProject(project.id)"
          >
            <div class="flex min-w-0 items-center gap-3.5">
              <!-- Thumbnail Mini -->
              <div
                class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-studio-line bg-studio-tint"
              >
                <svg viewBox="0 0 100 120" class="h-7 w-6">
                  <rect
                    x="8"
                    y="8"
                    width="84"
                    height="104"
                    fill="var(--color-studio-surface)"
                    stroke="var(--color-studio-ink)"
                    stroke-width="2"
                  />
                  <rect
                    v-for="(r, idx) in project.previewRooms"
                    :key="idx"
                    :x="r.x"
                    :y="r.y"
                    :width="r.w"
                    :height="r.h"
                    :fill="r.color"
                    fill-opacity="0.6"
                  />
                </svg>
              </div>

              <div class="min-w-0">
                <h2
                  class="truncate text-xs font-bold text-studio-ink group-hover:text-studio-accent"
                >
                  {{ project.title }}
                </h2>
                <p class="truncate text-[11px] text-studio-muted">{{ project.tag }}</p>
              </div>
            </div>

            <!-- Metadata Tengah -->
            <div class="hidden items-center gap-6 font-mono text-[11px] text-studio-ink/75 md:flex">
              <span>{{ project.width }}×{{ project.length }} m</span>
              <span>{{ project.rooms }} Ruang</span>
              <span
                class="rounded bg-studio-accent/10 px-2 py-0.5 text-[10px] font-medium text-studio-accent"
              >
                KDB {{ project.kdb }}%
              </span>
            </div>

            <!-- Kanan: Waktu + Aksi -->
            <div class="flex shrink-0 items-center gap-3">
              <span class="text-[11px] text-studio-muted/70">{{ project.updatedAt }}</span>
              <button
                type="button"
                class="rounded-lg p-1.5 text-studio-muted/70 transition hover:bg-red-50 hover:text-red-500"
                @click="deleteProject(project.id, $event)"
              >
                <Trash2 class="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

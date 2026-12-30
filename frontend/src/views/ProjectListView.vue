<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { LayoutGrid, Grid3x3, List, LogOut, Plus, Search, Trash2 } from 'lucide-vue-next'
import { useAuth } from '../composables/useAuth.js'
import {
  createProject as createProjectRequest,
  deleteProject as deleteProjectRequest,
  fetchProjects,
} from '../services/projectsApi.js'

const router = useRouter()
const { user, logout } = useAuth()

// Mode tampilan: 'large' | 'compact' | 'list'
const viewMode = ref('large')
const searchQuery = ref('')
const projects = ref([])
const loading = ref(true)
const creatingProject = ref(false)
const showCreateDialog = ref(false)
const newProjectTitle = ref('')
const createError = ref('')
const projectToDelete = ref(null)
const deleteError = ref('')
const deletingProjectId = ref(null)
const errorMsg = ref('')

const filteredProjects = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return projects.value
  return projects.value.filter(
    (project) =>
      project.title.toLowerCase().includes(q) || (project.tag || '').toLowerCase().includes(q),
  )
})

function handleRequestError(error, fallback) {
  if (error.status === 401) {
    router.push({ name: 'login', query: { redirect: router.currentRoute.value.fullPath } })
    return
  }
  errorMsg.value = error.message || fallback
}

async function loadProjects() {
  loading.value = true
  errorMsg.value = ''
  try {
    projects.value = await fetchProjects()
  } catch (error) {
    handleRequestError(error, 'Daftar proyek tidak dapat dimuat.')
  } finally {
    loading.value = false
  }
}

function openCreateDialog() {
  newProjectTitle.value = ''
  createError.value = ''
  showCreateDialog.value = true
}

function closeCreateDialog() {
  if (creatingProject.value) return
  showCreateDialog.value = false
  createError.value = ''
}

async function submitCreateProject() {
  const title = newProjectTitle.value.trim()
  if (title.length < 2) {
    createError.value = 'Nama proyek minimal 2 karakter.'
    return
  }
  if (creatingProject.value) return

  creatingProject.value = true
  createError.value = ''
  try {
    const project = await createProjectRequest(title)
    projects.value.unshift(project)
    showCreateDialog.value = false
    router.push(`/studio/${project.id}`)
  } catch (error) {
    if (error.status === 401) {
      handleRequestError(error, 'Sesi berakhir. Silakan masuk kembali.')
      showCreateDialog.value = false
    } else {
      createError.value = error.message || 'Proyek baru gagal dibuat.'
    }
  } finally {
    creatingProject.value = false
  }
}

function openProject(id) {
  router.push(`/studio/${id}`)
}

function requestDeleteProject(project, event) {
  event.stopPropagation()
  projectToDelete.value = project
  deleteError.value = ''
}

function cancelDeleteProject() {
  if (deletingProjectId.value) return
  projectToDelete.value = null
  deleteError.value = ''
}

async function confirmDeleteProject() {
  const project = projectToDelete.value
  if (!project || deletingProjectId.value) return

  deletingProjectId.value = project.id
  deleteError.value = ''
  try {
    await deleteProjectRequest(project.id)
    projects.value = projects.value.filter((item) => item.id !== project.id)
    projectToDelete.value = null
  } catch (error) {
    if (error.status === 401) {
      handleRequestError(error, 'Sesi berakhir. Silakan masuk kembali.')
      projectToDelete.value = null
    } else {
      deleteError.value = error.message || 'Proyek gagal dihapus.'
    }
  } finally {
    deletingProjectId.value = null
  }
}

async function handleLogout() {
  await logout()
  router.push('/login')
}

onMounted(loadProjects)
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
          class="inline-flex items-center justify-center gap-2 rounded-xl bg-studio-accent px-4 py-2.5 text-xs font-semibold text-studio-surface shadow-sm shadow-studio-accent/25 transition hover:bg-studio-accent-hover disabled:cursor-not-allowed disabled:opacity-60"
          :disabled="creatingProject"
          @click="openCreateDialog"
        >
          <Plus class="h-4 w-4" :stroke-width="2.2" />
          <span>{{ creatingProject ? 'Membuat...' : 'Project Baru' }}</span>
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

      <div
        v-if="errorMsg"
        class="mb-5 flex items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700"
        role="alert"
      >
        <span>{{ errorMsg }}</span>
        <button
          v-if="loading === false && projects.length === 0"
          type="button"
          class="shrink-0 font-semibold underline"
          @click="loadProjects"
        >
          Coba lagi
        </button>
      </div>

      <div
        v-if="loading"
        class="flex min-h-64 items-center justify-center rounded-2xl border border-studio-line bg-studio-surface/65 text-sm text-studio-muted"
        role="status"
      >
        Memuat proyek dari server...
      </div>
      <div
        v-else-if="filteredProjects.length === 0"
        class="flex min-h-64 flex-col items-center justify-center rounded-2xl border border-studio-line bg-studio-surface/65 p-6 text-center"
      >
        <p class="text-sm font-semibold text-studio-ink">
          {{ searchQuery ? 'Proyek tidak ditemukan' : 'Belum ada proyek' }}
        </p>
        <p class="mt-1 text-xs text-studio-muted">
          {{
            searchQuery
              ? 'Coba kata kunci lain atau hapus pencarian.'
              : 'Buat proyek pertama untuk mulai merancang denah.'
          }}
        </p>
        <button
          v-if="searchQuery"
          type="button"
          class="mt-4 text-xs font-semibold text-studio-accent hover:underline"
          @click="searchQuery = ''"
        >
          Hapus pencarian
        </button>
        <button
          v-else
          type="button"
          class="mt-4 inline-flex items-center gap-2 rounded-xl bg-studio-accent px-4 py-2.5 text-xs font-semibold text-studio-surface hover:bg-studio-accent-hover disabled:opacity-60"
          :disabled="creatingProject"
          @click="openCreateDialog"
        >
          <Plus class="h-4 w-4" />
          {{ creatingProject ? 'Membuat...' : 'Buat Project Pertama' }}
        </button>
      </div>

      <!-- MODE 1: LARGE GRID -->
      <div
        v-else-if="viewMode === 'large'"
        class="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3"
      >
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
              {{
                project.hasLotSize
                  ? `${project.width}×${project.length}M • ${project.width * project.length}M²`
                  : 'Kavling belum diatur'
              }}
            </span>

            <button
              type="button"
              title="Hapus project"
              class="absolute top-3 right-3 rounded-lg border border-studio-line bg-studio-surface/90 p-1.5 text-studio-muted/70 opacity-0 transition group-hover:opacity-100 hover:border-red-200 hover:text-red-500 disabled:cursor-wait disabled:opacity-50"
              :disabled="deletingProjectId === project.id"
              @click="requestDeleteProject(project, $event)"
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
              <text
                v-if="!project.previewRooms.length"
                x="50"
                y="62"
                fill="var(--color-studio-muted)"
                font-size="8"
                text-anchor="middle"
              >
                Belum ada denah
              </text>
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
                <p class="mt-0.5 text-[11px] text-studio-muted">
                  {{ project.tag || 'Belum ada brief' }}
                </p>
              </div>
              <span
                v-if="project.kdb !== null"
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
          class="flex min-h-[260px] flex-col items-center justify-center rounded-2xl border-2 border-dashed border-studio-accent/30 bg-studio-surface/40 p-6 text-center transition hover:border-studio-accent hover:bg-studio-surface/70 disabled:cursor-not-allowed disabled:opacity-60"
          :disabled="creatingProject"
          @click="openCreateDialog"
        >
          <div
            class="flex h-11 w-11 items-center justify-center rounded-2xl bg-studio-accent/10 text-studio-accent"
          >
            <Plus class="h-5 w-5" />
          </div>
          <span class="mt-3 text-xs font-bold text-studio-ink">{{
            creatingProject ? 'Membuat proyek...' : 'Buat Denah Baru'
          }}</span>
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
              <text
                v-if="!project.previewRooms.length"
                x="50"
                y="62"
                fill="var(--color-studio-muted)"
                font-size="8"
                text-anchor="middle"
              >
                Belum ada denah
              </text>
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
            <span>
              {{
                project.hasLotSize
                  ? `${project.width}×${project.length}m • ${project.rooms}R`
                  : 'Kavling belum diatur'
              }}
            </span>
            <span>{{ project.updatedAt }}</span>
          </div>
        </div>

        <button
          type="button"
          class="flex min-h-[164px] flex-col items-center justify-center rounded-2xl border-2 border-dashed border-studio-accent/30 bg-studio-surface/40 p-4 text-center transition hover:border-studio-accent hover:bg-studio-surface/70 disabled:cursor-not-allowed disabled:opacity-60"
          :disabled="creatingProject"
          @click="openCreateDialog"
        >
          <Plus class="h-5 w-5 text-studio-accent" />
          <span class="mt-1 text-xs font-semibold text-studio-ink">{{
            creatingProject ? 'Membuat...' : 'Project Baru'
          }}</span>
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
            class="group flex cursor-pointer items-center justify-between gap-4 px-4 py-3 transition hover:bg-studio-accent/5"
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
                <p class="truncate text-[11px] text-studio-muted">
                  {{ project.tag || 'Belum ada brief' }}
                </p>
              </div>
            </div>

            <!-- Metadata Tengah -->
            <div class="hidden items-center gap-6 font-mono text-[11px] text-studio-ink/75 md:flex">
              <span v-if="project.hasLotSize">{{ project.width }}×{{ project.length }} m</span>
              <span>{{ project.rooms }} Ruang</span>
              <span
                v-if="project.kdb !== null"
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
                class="rounded-lg p-1.5 text-studio-muted/70 transition hover:bg-red-50 hover:text-red-500 disabled:cursor-wait disabled:opacity-50"
                :disabled="deletingProjectId === project.id"
                @click="requestDeleteProject(project, $event)"
              >
                <Trash2 class="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </main>

    <div
      v-if="showCreateDialog"
      class="fixed inset-0 z-50 flex items-center justify-center bg-studio-ink/35 p-4 backdrop-blur-sm"
      @click.self="closeCreateDialog"
    >
      <section
        class="w-full max-w-md rounded-2xl border border-studio-surface/80 bg-studio-surface p-6 shadow-2xl shadow-studio-ink/20"
        role="dialog"
        aria-modal="true"
        aria-labelledby="create-project-title"
      >
        <h2 id="create-project-title" class="text-lg font-bold text-studio-ink">
          Buat project baru
        </h2>

        <form class="mt-2" @submit.prevent="submitCreateProject">
          <label for="new-project-name" class="mb-2 block text-xs font-semibold text-studio-ink/80">
            Nama project
          </label>
          <input
            id="new-project-name"
            v-model="newProjectTitle"
            type="text"
            minlength="2"
            maxlength="140"
            required
            autofocus
            placeholder="Contoh: Rumah Keluarga Ahmad"
            class="w-full rounded-xl border border-studio-line bg-studio-surface px-3.5 py-3 text-sm text-studio-ink outline-none transition placeholder:text-studio-muted/60 focus:border-studio-accent focus:ring-4 focus:ring-studio-accent/10"
            :disabled="creatingProject"
            @input="createError = ''"
          />
          <p v-if="createError" class="mt-2 text-xs text-red-600" role="alert">
            {{ createError }}
          </p>

          <div class="mt-6 flex justify-end gap-2">
            <button
              type="button"
              class="rounded-xl border border-studio-line px-4 py-2.5 text-xs font-semibold text-studio-muted transition hover:bg-studio-tint disabled:opacity-50"
              :disabled="creatingProject"
              @click="closeCreateDialog"
            >
              Batal
            </button>
            <button
              type="submit"
              class="rounded-xl bg-studio-accent px-4 py-2.5 text-xs font-semibold text-studio-surface transition hover:bg-studio-accent-hover disabled:cursor-wait disabled:opacity-60"
              :disabled="creatingProject || newProjectTitle.trim().length < 2"
            >
              {{ creatingProject ? 'Membuat...' : 'Buat & masuk Studio' }}
            </button>
          </div>
        </form>
      </section>
    </div>

    <div
      v-if="projectToDelete"
      class="fixed inset-0 z-50 flex items-center justify-center bg-studio-ink/35 p-4 backdrop-blur-sm"
      @click.self="cancelDeleteProject"
    >
      <section
        class="w-full max-w-md rounded-2xl border border-studio-surface/80 bg-studio-surface p-6 shadow-2xl shadow-studio-ink/20"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="delete-project-title"
        aria-describedby="delete-project-description"
      >
        <h2 id="delete-project-title" class="text-lg font-bold text-studio-ink">Hapus project?</h2>
        <p id="delete-project-description" class="mt-2 text-sm leading-6 text-studio-muted">
          Project <strong class="font-semibold text-studio-ink">{{ projectToDelete.title }}</strong>
          akan dihapus permanen. Tindakan ini tidak dapat dibatalkan.
        </p>
        <p v-if="deleteError" class="mt-3 text-xs text-red-600" role="alert">
          {{ deleteError }}
        </p>
        <div class="mt-6 flex justify-end gap-2">
          <button
            type="button"
            class="rounded-xl border border-studio-line px-4 py-2.5 text-xs font-semibold text-studio-muted transition hover:bg-studio-tint disabled:opacity-50"
            :disabled="Boolean(deletingProjectId)"
            @click="cancelDeleteProject"
          >
            Batal
          </button>
          <button
            type="button"
            class="rounded-xl bg-red-600 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-red-700 disabled:cursor-wait disabled:opacity-60"
            :disabled="Boolean(deletingProjectId)"
            @click="confirmDeleteProject"
          >
            {{ deletingProjectId ? 'Menghapus...' : 'Ya, hapus project' }}
          </button>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import AppHeader from '../components/common/AppHeader.vue'
import InspectorPanel from '../components/studio/InspectorPanel.vue'
import PreviewPanel from '../components/studio/PreviewPanel.vue'
import StudioSidebar from '../components/studio/StudioSidebar.vue'
import WorkspaceOverview from '../components/studio/WorkspaceOverview.vue'
import { presets } from '../data/presets.js'
import { useStudio } from '../composables/useStudio.js'
import { fetchProject } from '../services/projectsApi.js'

const props = defineProps({
  id: {
    type: String,
    required: true,
  },
})

const {
  input,
  layout,
  selectedId,
  selectedRoom,
  projectTitle,
  loadProject,
  busy,
  elapsedSeconds,
  assistantReply,
  customPlan,
  modelOptions,
  selectedModel,
  totalArea,
  builtArea,
  gardenArea,
  kdb,
  greenAreaPercent,
  ventilationOk,
  roomCount,
  applyPreset,
  selectRoom,
  generate,
  exportCurrentPlan,
} = useStudio({ empty: true })

const xray = ref(false)
const roof = ref(false)
const projectLoading = ref(true)
const projectError = ref('')

onMounted(async () => {
  try {
    const result = await fetchProject(props.id)
    loadProject(result.project)
  } catch (error) {
    projectError.value = error.message || 'Project tidak dapat dimuat.'
  } finally {
    projectLoading.value = false
  }
})
</script>

<template>
  <div class="h-dvh min-h-0 w-full overflow-hidden">
    <AppHeader back-to="/projects" back-label="Project Saya" />

    <main
      class="h-[calc(100dvh-56px)] min-h-0 grid grid-cols-1 gap-4 p-4 lg:grid-cols-[300px_minmax(0,1fr)_300px] xl:grid-cols-[320px_minmax(0,1fr)_320px]"
    >
      <StudioSidebar
        :input="input"
        :presets="presets"
        :busy="busy"
        :elapsed-seconds="elapsedSeconds"
        :assistant-reply="assistantReply"
        :model-options="modelOptions"
        :selected-model="selectedModel"
        @update:input="input = $event"
        @update:selected-model="selectedModel = $event"
        @generate="generate"
        @select-preset="applyPreset"
      />

      <section class="min-w-0 min-h-0 flex flex-col gap-3.5">
        <WorkspaceOverview
          :project-title="projectTitle"
          :custom-plan="customPlan"
          :total-area="totalArea"
          :lot-width="layout.kavling.lebar"
          :lot-length="layout.kavling.panjang"
          :built-area="builtArea"
          :garden-area="gardenArea"
          :kdb="kdb"
          :green-area-percent="greenAreaPercent"
          :room-count="roomCount"
          :total-rooms="layout.ruangan.length"
          @export="exportCurrentPlan"
        />

        <PreviewPanel
          :layout="layout"
          :selected-id="selectedId"
          :xray="xray"
          :roof="roof"
          :loading="projectLoading"
          :error="projectError"
          @select-room="selectRoom"
          @toggle-xray="xray = !xray"
          @toggle-roof="roof = !roof"
          @export="exportCurrentPlan"
        />

        <footer
          class="flex shrink-0 items-center justify-between px-1 text-[10px] text-studio-muted/70"
        >
          <span>Denah konseptual untuk eksplorasi tata ruang, bukan gambar kerja konstruksi.</span>
          <span class="font-semibold tracking-wide">GITARCH © 2025</span>
        </footer>
      </section>

      <InspectorPanel
        :selected="selectedRoom"
        :rooms="layout.ruangan"
        :kdb="kdb"
        :green-area-percent="greenAreaPercent"
        :ventilation-ok="ventilationOk"
        :has-garden="gardenArea > 0"
        @select-room="selectRoom"
      />
    </main>
  </div>
</template>
